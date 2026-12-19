"""Multi-dimensional audio scoring. Every metric is lower = better; never collapse to one number.

`score(ref, syn, sr, mask=None)` returns a dict with keys in `METRIC_KEYS`.
`mask` is an optional per-sample array (bool or 0..1 weights, len >= min(len(ref), len(syn)));
frames with weight 0 are ignored, so unconfirmed-pitch regions can be frozen out.
Analysis of originals is fine here; this module never produces audio for final renders.
"""
from __future__ import annotations

import numpy as np
from scipy import signal

METRIC_KEYS = ("multiscale_spec", "onset", "decay_env", "harmonic_ratio", "pitch_traj", "perceptual")
_EPS = 1e-10
_FLOOR_DB = -70.0


def _prep(ref, syn, mask):
    ref = np.asarray(ref, dtype=np.float64).reshape(-1) if np.ndim(ref) < 2 else np.asarray(ref, dtype=np.float64).mean(axis=-1)
    syn = np.asarray(syn, dtype=np.float64).reshape(-1) if np.ndim(syn) < 2 else np.asarray(syn, dtype=np.float64).mean(axis=-1)
    n = min(len(ref), len(syn))
    ref, syn = ref[:n], syn[:n]
    if mask is None:
        m = np.ones(n)
    else:
        m = np.asarray(mask, dtype=np.float64).reshape(-1)
        m = np.pad(m, (0, max(0, n - len(m))), constant_values=0.0)[:n]
    return ref, syn, m


def _stft(x, n_fft, hop):
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    _, _, z = signal.stft(x, nperseg=n_fft, noverlap=n_fft - hop, window="hann", boundary=None, padded=False)
    return np.abs(z)  # (bins, frames)


def _frame_weights(m, n_fft, hop, n_frames):
    """Mean mask over each STFT frame; 0 if any sample in it is masked out."""
    w = np.zeros(n_frames)
    for i in range(n_frames):
        seg = m[i * hop:i * hop + n_fft]
        # a frame touching any zero-weight (frozen) sample is dropped
        w[i] = seg.mean() if len(seg) and seg.min() > 0 else 0.0
    return w


def _wmean(v, w):
    s = w.sum()
    return float(np.dot(v, w) / s) if s > 0 else 0.0


def _db(mag):
    return 20.0 * np.log10(mag + _EPS)


def multiscale_spec(ref, syn, sr, m):
    """Mean |log-magnitude difference| (dB) over several FFT sizes. Sees spectrum shape and level."""
    out = []
    for n_fft in (512, 1024, 2048, 4096):
        hop = n_fft // 4
        a, b = _stft(ref, n_fft, hop), _stft(syn, n_fft, hop)
        floor = _db(a).max() - 80.0  # floor relative to the reference peak, so gain errors show
        d = np.abs(np.maximum(_db(a), floor) - np.maximum(_db(b), floor))
        w = _frame_weights(m, n_fft, hop, d.shape[1])
        out.append(_wmean(d.mean(axis=0), w))
    return float(np.mean(out))


def _mel_flux(x, sr, n_fft=1024, hop=256, n_mels=40):
    mag = _stft(x, n_fft, hop)
    fb = _bark_bank(sr, n_fft, n_mels, fmax=min(sr / 2, 16000))
    e = np.log1p(1000.0 * (fb @ (mag ** 2)) / n_fft)
    flux = np.maximum(np.diff(e, axis=1), 0).sum(axis=0)
    return np.concatenate([[0.0], flux]), hop


def onset(ref, syn, sr, m):
    """1 - peak normalised cross-correlation of onset-strength curves, with +-30 ms tolerance."""
    fa, hop = _mel_flux(ref, sr)
    fb, _ = _mel_flux(syn, sr)
    w = _frame_weights(m, 1024, hop, len(fa))
    fa, fb = fa * (w > 0), fb * (w > 0)
    k = max(1, int(round(0.01 * sr / hop)))
    sm = np.hanning(2 * k + 1)
    fa, fb = np.convolve(fa, sm, "same"), np.convolve(fb, sm, "same")
    na, nb = np.linalg.norm(fa), np.linalg.norm(fb)
    if na < _EPS and nb < _EPS:
        return 0.0
    if na < _EPS or nb < _EPS:
        return 1.0
    tol = max(1, int(round(0.03 * sr / hop)))
    best = max(float(np.dot(fa[max(0, s):len(fa) + min(0, s)], fb[max(0, -s):len(fb) + min(0, -s)])) for s in range(-tol, tol + 1))
    return float(1.0 - best / (na * nb))


def decay_env(ref, syn, sr, m):
    """Mean |dB difference| of RMS envelopes (10 ms frames) in low/mid/high bands; decay shape and tails."""
    hop = max(1, int(0.01 * sr))
    n_fft = 4 * hop
    n_fft = 1 << int(np.ceil(np.log2(max(n_fft, 64))))
    a, b = _stft(ref, n_fft, hop), _stft(syn, n_fft, hop)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    w = _frame_weights(m, n_fft, hop, a.shape[1])
    ds = []
    for lo, hi in ((20, 300), (300, 2000), (2000, sr / 2)):
        sel = (freqs >= lo) & (freqs < hi)
        if not sel.any():
            continue
        ea = np.maximum(_db(np.sqrt((a[sel] ** 2).mean(axis=0))), _FLOOR_DB)
        eb = np.maximum(_db(np.sqrt((b[sel] ** 2).mean(axis=0))), _FLOOR_DB)
        ds.append(_wmean(np.abs(ea - eb), w))
    return float(np.mean(ds)) if ds else 0.0


def _harmonic_fraction(x, n_fft=2048, hop=512):
    """Per-frame harmonic energy fraction via median-filter separation (horizontal vs vertical)."""
    s = _stft(x, n_fft, hop) ** 2
    harm = signal.medfilt2d(s, (1, 9))
    perc = signal.medfilt2d(s, (9, 1))
    hm = harm ** 2 / (harm ** 2 + perc ** 2 + _EPS)
    tot = s.sum(axis=0)
    frac = (hm * s).sum(axis=0) / (tot + _EPS)
    return frac, tot, n_fft, hop


def harmonic_ratio(ref, syn, sr, m):
    """Mean |difference| of per-frame harmonic energy fraction (0..1): tonal vs noisy/percussive balance."""
    fa, ta, n_fft, hop = _harmonic_fraction(ref)
    fb, tb, _, _ = _harmonic_fraction(syn)
    w = _frame_weights(m, n_fft, hop, len(fa))
    gate = ((ta > 1e-9) | (tb > 1e-9)).astype(float)
    return _wmean(np.abs(fa - fb), w * gate)


def _dominant_pitch(x, sr, n_fft=8192, hop=1024):
    mag = _stft(x, n_fft, hop)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    sel = np.where((freqs >= 50) & (freqs <= 4000))[0]
    sub = mag[sel]
    idx = sub.argmax(axis=0)
    k = sel[idx]
    cols = np.arange(mag.shape[1])
    a = np.log(mag[np.clip(k - 1, 0, None), cols] + _EPS)
    b = np.log(mag[k, cols] + _EPS)
    c = np.log(mag[np.clip(k + 1, None, mag.shape[0] - 1), cols] + _EPS)
    den = a - 2 * b + c
    off = 0.5 * (a - c) / np.where(np.abs(den) > 1e-9, den, 1.0) * (np.abs(den) > 1e-9)
    f = (k + np.clip(off, -1, 1)) * sr / n_fft
    level = _db(sub.max(axis=0))
    return f, level, n_fft, hop


def pitch_traj(ref, syn, sr, m):
    """Mean |cents| error of the dominant-partial trajectory on frames where both are audible (cap 1200)."""
    fa, la, n_fft, hop = _dominant_pitch(ref, sr)
    fb, lb, _, _ = _dominant_pitch(syn, sr)
    w = _frame_weights(m, n_fft, hop, len(fa))
    thr = max(la.max(), lb.max()) - 50.0
    ok = ((la > thr) & (lb > thr)).astype(float)
    cents = np.minimum(np.abs(1200.0 * np.log2(np.maximum(fa, 1.0) / np.maximum(fb, 1.0))), 1200.0)
    if (w * ok).sum() <= 0:
        audible = (la > thr) | (lb > thr)
        return 1200.0 if (w * audible).sum() > 0 and la.max() > -100 + 0 and lb.max() > -100 else 0.0
    return _wmean(cents, w * ok)


def _bark_bank(sr, n_fft, n_bands, fmax):
    """Triangular filterbank equally spaced on the Bark scale (Traunmuller)."""
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    bark = lambda f: 26.81 * f / (1960.0 + f) - 0.53
    inv = lambda z: 1960.0 * (z + 0.53) / (26.28 - z)
    edges = inv(np.linspace(bark(20.0), min(bark(fmax), 26.0), n_bands + 2))
    fb = np.zeros((n_bands, len(freqs)))
    for i in range(n_bands):
        lo, c, hi = edges[i], edges[i + 1], edges[i + 2]
        up = (freqs - lo) / max(c - lo, _EPS)
        dn = (hi - freqs) / max(hi - c, _EPS)
        fb[i] = np.clip(np.minimum(up, dn), 0, None)
    return fb


def _a_weight_db(f):
    f = np.maximum(f, 1.0)
    f2 = f ** 2
    ra = (12194.0 ** 2 * f2 ** 2) / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194.0 ** 2))
    return 20 * np.log10(ra + _EPS) + 2.0


def perceptual(ref, syn, sr, m):
    """Bark-band specific loudness (power^0.3, A-weighted) distance, weighted by reference loudness."""
    n_fft, hop = 2048, 512
    a, b = _stft(ref, n_fft, hop) ** 2, _stft(syn, n_fft, hop) ** 2
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    aw = 10 ** (_a_weight_db(freqs) / 10.0)
    fb = _bark_bank(sr, n_fft, 24, fmax=min(sr / 2, 15500))
    la = ((fb @ (a * aw[:, None])) / n_fft + 1e-12) ** 0.3
    lb = ((fb @ (b * aw[:, None])) / n_fft + 1e-12) ** 0.3
    wf = _frame_weights(m, n_fft, hop, la.shape[1])
    band = np.abs(la - lb) / (la.sum(axis=0, keepdims=True) + _EPS)  # relative, per frame, all bands
    loud = la.sum(axis=0)
    return _wmean(band.sum(axis=0), wf * loud / (loud.mean() + _EPS))


def score(ref: np.ndarray, syn: np.ndarray, sr: int, mask=None) -> dict[str, float]:
    """Return all metrics (lower is better). Lengths are truncated to the shorter signal."""
    r, s, m = _prep(ref, syn, mask)
    fns = {"multiscale_spec": multiscale_spec, "onset": onset, "decay_env": decay_env,
           "harmonic_ratio": harmonic_ratio, "pitch_traj": pitch_traj, "perceptual": perceptual}
    return {k: float(fns[k](r, s, sr, m)) for k in METRIC_KEYS}


def loudness_db(x, sr) -> float:
    """Gated A-weighted RMS level in dB (frames within 30 dB of the loudest are averaged)."""
    x = np.asarray(x, dtype=np.float64).reshape(-1) if np.ndim(x) < 2 else np.asarray(x, dtype=np.float64).mean(axis=-1)
    n_fft = 4096
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    mag = _stft(x, n_fft, n_fft // 2)
    aw = 10 ** (_a_weight_db(np.fft.rfftfreq(n_fft, 1.0 / sr)) / 20.0)
    p = ((mag * aw[:, None]) ** 2).sum(axis=0)
    if p.max() <= 0:
        return -200.0
    keep = p > p.max() * 1e-3
    return float(10 * np.log10(p[keep].mean() + _EPS))


def equal_loudness(a, b, sr, target_db=None, peak=0.98):
    """Scale a and b to the same gated A-weighted loudness. Returns (a2, b2).

    With target_db None the pair meets at the mean of their levels. Both are then scaled down by the
    same factor if either would clip, so the pair stays equal-loudness.
    """
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    la, lb = loudness_db(a, sr), loudness_db(b, sr)
    t = 0.5 * (la + lb) if target_db is None else target_db
    a2, b2 = a * 10 ** ((t - la) / 20.0), b * 10 ** ((t - lb) / 20.0)
    pk = max(np.abs(a2).max(initial=0.0), np.abs(b2).max(initial=0.0))
    if pk > peak:
        a2, b2 = a2 * peak / pk, b2 * peak / pk
    return a2, b2


def match_loudness(items, sr, peak=0.98):
    """Equal-loudness for any number of signals (blind sets with several candidates)."""
    levels = [loudness_db(x, sr) for x in items]
    t = float(np.mean(levels))
    out = [np.asarray(x, dtype=np.float64) * 10 ** ((t - l) / 20.0) for x, l in zip(items, levels)]
    pk = max(np.abs(o).max(initial=0.0) for o in out)
    if pk > peak:
        out = [o * peak / pk for o in out]
    return out
