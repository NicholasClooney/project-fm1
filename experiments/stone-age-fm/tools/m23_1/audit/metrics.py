"""Descriptor metrics for the audit: level, loudness, dynamics, band balance, transients, decay.

None of these is a score; they describe what differs between two renders so the differences can be
compared with what the Marinas scorer rewards."""
from __future__ import annotations
import numpy as np
from scipy import signal
from .common import SR, lab, rms, db

BANDS = (("sub<120", 20, 120), ("low120-500", 120, 500), ("mid500-2k", 500, 2000), ("hi2k-6k", 2000, 6000), ("air>6k", 6000, 20000))


def _shelf(sr):
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = np.tan(np.pi * f0 / sr); Vh = 10 ** (G / 20); Vb = Vh ** 0.4996667741545416
    a0 = 1 + K / Q + K * K
    return np.array([(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]), \
        np.array([1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0])


def _hp(sr):
    f0, Q = 38.13547087602444, 0.5003270373238773
    K = np.tan(np.pi * f0 / sr); a0 = 1 + K / Q + K * K
    return np.array([1, -2, 1.0]), np.array([1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0])


def k_weight(x, sr=SR):
    b, a = _shelf(sr); y = signal.lfilter(b, a, x)
    b, a = _hp(sr); return signal.lfilter(b, a, y)


def lufs(x, sr=SR):
    """Integrated loudness, BS.1770-4 style (mono, absolute gate -70, relative gate -10)."""
    y = k_weight(x, sr); n = int(.4 * sr); h = n // 4
    z = np.array([np.mean(y[i:i + n] ** 2) for i in range(0, len(y) - n + 1, h)])
    l = -0.691 + 10 * np.log10(z + 1e-12)
    z1 = z[l > -70]
    if not len(z1):
        return -70.0
    g = -0.691 + 10 * np.log10(z1.mean()) - 10
    z2 = z1[(-0.691 + 10 * np.log10(z1 + 1e-12)) > g]
    return float(-0.691 + 10 * np.log10(z2.mean() + 1e-12))


def short_term_range(x, sr=SR):
    """Spread (p95 - p10, dB) of 400 ms K-weighted loudness over frames above -50 dB of the loudest."""
    y = k_weight(x, sr); n = int(.4 * sr); h = n // 2
    l = np.array([10 * np.log10(np.mean(y[i:i + n] ** 2) + 1e-12) for i in range(0, len(y) - n + 1, h)])
    l = l[l > l.max() - 50]
    return float(np.percentile(l, 95) - np.percentile(l, 10))


def band_db(x, sr=SR):
    n = 4096
    sp = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, n)[::n // 2] * np.hanning(n), axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1 / sr); tot = sp.sum() + 1e-18
    return {nm: float(10 * np.log10(sp[:, (f >= lo) & (f < hi)].sum() / tot + 1e-12)) for nm, lo, hi in BANDS}


def centroid(x, sr=SR):
    n = 4096
    sp = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, n)[::n // 2] * np.hanning(n), axis=1))
    f = np.fft.rfftfreq(n, 1 / sr)
    return float((sp.sum(0) * f).sum() / (sp.sum() + 1e-12))


def onsets(x, sr=SR, hop=256):
    """Onset times (s) and strengths from the lab's mel flux, picked with a fixed relative threshold."""
    fl, h = lab("score")._mel_flux(x, sr, hop=hop)
    fl = fl / (fl.max() + 1e-12)
    pk, _ = signal.find_peaks(fl, height=.12, distance=int(.04 * sr / hop))
    return pk * hop / sr, fl[pk]


def transient_stats(x, sr=SR):
    """Per detected onset: attack ratio (energy 0-15 ms / 15-100 ms after it, dB) and 20 dB decay time."""
    t, st = onsets(x, sr)
    env = np.sqrt(np.maximum(signal.fftconvolve(x ** 2, np.ones(int(.004 * sr)) / int(.004 * sr), mode="same"), 0))
    ratios, decays = [], []
    for ti in t:
        i = int(ti * sr)
        a = x[i:i + int(.015 * sr)]; b = x[i + int(.015 * sr):i + int(.1 * sr)]
        if len(b) < 100:
            continue
        ratios.append(10 * np.log10((np.mean(a ** 2) + 1e-14) / (np.mean(b ** 2) + 1e-14)))
        seg = env[i:i + int(.6 * sr)]
        if len(seg) > 50 and seg.max() > 0:
            k = np.argmax(seg); below = np.where(seg[k:] < seg[k] * .1)[0]
            decays.append((below[0] if len(below) else len(seg) - k) / sr)
    return {"onsets": int(len(t)), "onset_strength_mean": float(st.mean()) if len(st) else 0.0,
            "attack_ratio_db_median": float(np.median(ratios)) if ratios else 0.0,
            "decay20_s_median": float(np.median(decays)) if decays else 0.0}


def clip_stats(x):
    return {"peak": float(np.abs(x).max()), "frac>0.7": float(np.mean(np.abs(x) > .7)),
            "crest_db": float(20 * np.log10((np.abs(x).max() + 1e-12) / rms(x)))}


def describe(x, sr=SR):
    d = {"rms_db": db(rms(x)), "lufs": lufs(x, sr), "a_loud_db": lab("score").loudness_db(x, sr), "st_range_db": short_term_range(x, sr),
         "centroid_hz": centroid(x, sr)}
    d.update(clip_stats(x)); d.update(transient_stats(x, sr)); d["bands"] = band_db(x, sr)
    return d
