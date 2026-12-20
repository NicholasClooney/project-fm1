"""Sample-accurate alignment of repeated onsets and robust averaging. Pure numpy/scipy.

A "snippet" is a (n, 2) float array cut from `pre` samples before a guessed onset to `core + pre` after it, so the true onset
can sit anywhere within +-pre of the guess. Alignment slides a core window of `core` samples over the snippet.
"""
import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d

SR = 22050


def whiten(y, sr=SR):
    """Locally whitened, band-limited mono signal: emphasises transients and partials, drops level and slow spectral tilt."""
    f, _, z = signal.stft(y, sr, nperseg=1024, noverlap=768)
    z = z * ((np.minimum(f / 1700, 1) ** 0.75) * np.clip((9100 - f) / 2300, 0, 1))[:, None]
    z = z / np.maximum(0.0009, gaussian_filter1d(np.abs(z), 2, axis=0)) ** 0.54
    return signal.istft(z, sr, nperseg=1024, noverlap=768)[1].astype(np.float32)[: len(y)]


def best_lag(ref_core, snip, pre):
    """Offset in [0, 2*pre] where `ref_core` best matches the snippet (both whitened mono), and the normalised correlation."""
    core = len(ref_core)
    n = len(snip)
    m = n + core
    nfft = 1 << (m - 1).bit_length()
    cc = np.fft.irfft(np.fft.rfft(snip, nfft) * np.conj(np.fft.rfft(ref_core, nfft)), nfft)[: n - core + 1]
    cs = np.concatenate([[0.0], np.cumsum(snip.astype(np.float64) ** 2)])
    den = np.sqrt(np.maximum(cs[core:] - cs[: n - core + 1], 1e-9)) * (np.linalg.norm(ref_core) + 1e-9)
    c = cc / den
    k = int(np.argmax(c))
    return k, float(c[k])


def shift_core(snip, lag, core):
    return snip[lag: lag + core]


def refine(white, pre, core, min_corr, groups=None, rounds=3):
    """Pick a reference, align every snippet to it, iterate with the median template.

    white: whitened mono snippets, each `core + 2*pre` long; groups: a label per snippet (its track). The reference is the
    snippet whose best match in each other group is highest on average over its five best groups, so it must agree across tracks
    and not just inside one loop. Returns (lags, corrs, members, template): lags in [0, 2*pre] (pre = no shift), corrs the normalised
    correlation with the final template, members = corrs >= min_corr.
    """
    n = len(white)
    if n == 0:
        return np.zeros(0, int), np.zeros(0), np.zeros(0, bool), None
    groups = list(groups) if groups is not None else list(range(n))
    cores = [w[pre: pre + core] for w in white]
    score = np.zeros(n)
    for i in range(n):
        best = {}
        for j in range(n):
            if groups[j] != groups[i]:
                best[groups[j]] = max(best.get(groups[j], 0.0), best_lag(cores[i], white[j], pre)[1])
        top = sorted(best.values(), reverse=True)[:5]
        score[i] = np.mean(top) if top else 0.0
    ref = cores[int(np.argmax(score))]
    lags, corrs = np.zeros(n, int), np.zeros(n)
    for _ in range(rounds):
        for i in range(n):
            lags[i], corrs[i] = best_lag(ref, white[i], pre)
        keep = corrs >= min_corr
        if keep.sum() >= 2:
            ref = np.median(np.stack([shift_core(white[i], lags[i], core) for i in np.where(keep)[0]]), axis=0)
    for i in range(n):
        lags[i], corrs[i] = best_lag(ref, white[i], pre)
    return lags, corrs, corrs >= min_corr, ref


def unit_gain(x, template):
    """Scale x so that its projection on the template is 1 (equal weight per source regardless of level)."""
    g = float((x * template).sum() / ((template * template).sum() + 1e-12))
    return x / g if g > 1e-6 else x


def robust_mean(stack):
    """Per-sample mean of the stack after dropping the extreme 20% each side (median if fewer than 5)."""
    s = np.sort(stack, axis=0)
    n = len(s)
    k = int(0.2 * n) if n >= 5 else 0
    return np.median(stack, axis=0) if n < 5 else s[k: n - k].mean(axis=0)


def coherence_average(sources, nperseg=512, floor=1.5, full=0.75):
    """Average equal-weight sources (list of (n, ch)) in the STFT domain and mask by coherence.

    coherence(bin) = |mean of the complex values| / mean of their magnitudes: 1 when all sources agree in phase and size,
    about 1/sqrt(T) for unrelated ones. The soft mask is 0 below floor/sqrt(T) and 1 above `full`.
    Returns (signal (n, ch), mean coherence in the 0 to 4 kHz band over the first 300 ms, per-bin coherence of channel 0).
    """
    src = np.stack(sources)  # T, n, ch
    t, n, ch = src.shape
    out = np.zeros((n, ch), np.float32)
    coh0 = None
    for c in range(ch):
        z = np.stack([signal.stft(src[i, :, c], SR, nperseg=nperseg, noverlap=nperseg * 3 // 4)[2] for i in range(t)])
        mean = z.mean(axis=0)
        coh = np.abs(mean) / (np.abs(z).mean(axis=0) + 1e-9)
        lo = floor / np.sqrt(t)
        mask = np.clip((coh - lo) / max(full - lo, 1e-3), 0, 1)
        out[:, c] = signal.istft(mean * mask, SR, nperseg=nperseg, noverlap=nperseg * 3 // 4)[1][:n]
        if c == 0:
            coh0 = coh
    return out, coh0
