"""Distance features of a clip against its undamaged reference. Every feature is 0 for a clip equal
to the reference; the sign says which way it moved (dB or log ratios)."""
import importlib.util
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from .ops import SR as NATIVE_SR

SR = 22050  # features are measured at the ear model's rate (clips are stereo at NATIVE_SR)
DOWN = NATIVE_SR // SR

_EAR = Path(__file__).resolve().parent.parent / "tools" / "ear_model.py"
_spec = importlib.util.spec_from_file_location("ear_model", _EAR)
ear = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ear)

NFFT = 1024
BAND_EDGES = (50, 100, 200, 350, 600, 1000, 1800, 3000, 5000, 7500, 10500)
BAND_NAMES = [f"band_{a}_{b}" for a, b in zip(BAND_EDGES[:-1], BAND_EDGES[1:])]
EXTRA = ["level_db", "tail_db", "frame_lsd_p50", "frame_lsd_p90", "frame_lsd_max", "chroma_p10", "chroma_mean",
         "lag_abs_ms", "lag_std_ms", "flux_corr",
         "side_db", "balance_db", "lr_corr", "side_low_db", "side_mid_db", "side_high_db"]
NAMES = list(ear.FEATURES) + BAND_NAMES + EXTRA
EPS = 1e-9
WINDOW_FRAMES = 52  # about 0.6 s of 256-sample hops


class Reference:
    """Everything about the undamaged clip that is reused for every damaged one."""

    def __init__(self, x):
        """x: (n, 2) stereo at NATIVE_SR."""
        self.lr = down(x)
        self.stereo = stereo_stats(self.lr)
        self.x = self.lr.mean(axis=1)
        self.mag = ear.stft_mag(self.x, NFFT)
        self.freqs = np.fft.rfftfreq(NFFT, 1 / SR)
        self.bands = band_log(self.mag, self.freqs)
        self.chroma = ear.chroma(self.mag, NFFT)
        self.flux = flux(self.mag)
        self.tail = tail_energy(self.mag)
        self.rms = float(np.sqrt(np.mean(self.lr ** 2)))


def down(x):
    """(n, 2) at NATIVE_SR -> (m, 2) at SR."""
    return resample_poly(np.asarray(x, dtype=float), 1, DOWN, axis=0)


def stereo_stats(lr):
    """Whole-clip stereo numbers: side/mid and left/right energy in dB, L-R correlation, side/mid per band."""
    mid, side = lr.mean(axis=1), (lr[:, 0] - lr[:, 1]) / 2
    fr = np.fft.rfftfreq(len(mid), 1 / SR)
    pm, ps = np.abs(np.fft.rfft(mid)) ** 2, np.abs(np.fft.rfft(side)) ** 2
    db = lambda a, b: float(10 * np.log10((a + 1e-12) / (b + 1e-12)))
    out = {"side_db": db((side ** 2).sum(), (mid ** 2).sum()),
           "balance_db": db((lr[:, 0] ** 2).sum(), (lr[:, 1] ** 2).sum()),
           "lr_corr": float(np.corrcoef(lr[:, 0], lr[:, 1])[0, 1]) if lr.std() > 0 else 1.0}
    for name, lo, hi in (("side_low_db", 40, 300), ("side_mid_db", 300, 3000), ("side_high_db", 3000, 10000)):
        sel = (fr >= lo) & (fr < hi)
        out[name] = db(ps[sel].sum(), pm[sel].sum())
    return out


def band_log(mag, freqs):
    out = []
    for a, b in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
        sel = (freqs >= a) & (freqs < b)
        out.append(10 * np.log10((mag[sel] ** 2).sum(axis=0) + 1e-12))
    return np.array(out)  # bands x frames


def flux(mag):
    return np.maximum(np.diff(np.log(mag + 1e-5), axis=1), 0).sum(axis=0)


def tail_energy(mag):
    """Depth of the quiet frames: mean level of the quietest 30 percent of frames minus the median
    level, in dB (more negative = deeper gaps between notes, a drier tail)."""
    lvl = 20 * np.log10(np.sqrt((mag ** 2).sum(axis=0)) + 1e-9)
    k = max(1, int(0.3 * len(lvl)))
    return float(np.sort(lvl)[:k].mean() - np.median(lvl))


def lags(a, b):
    """Per window lag (frames, positive: b is later) of flux b against flux a, and the correlation."""
    out, cs = [], []
    n = min(len(a), len(b))
    for s in range(0, n - WINDOW_FRAMES + 1, WINDOW_FRAMES // 2):
        u, v = a[s:s + WINDOW_FRAMES], b[s:s + WINDOW_FRAMES]
        u, v = u - u.mean(), v - v.mean()
        d = np.linalg.norm(u) * np.linalg.norm(v)
        if d < EPS:
            continue
        cc = np.correlate(v, u, mode="full") / d
        mid = len(u) - 1
        sl = cc[mid - 12:mid + 13]
        out.append(int(np.argmax(sl)) - 12)
        cs.append(float(sl.max()))
    return out, cs


def compute(ref, cand):
    """Feature dict of stereo `cand` (n, 2 at NATIVE_SR) against Reference `ref`."""
    lr = down(cand)
    n = min(len(lr), len(ref.x))
    lr = lr[:n]
    c = lr.mean(axis=1)
    f = ear.features(c, ref.x[:n])
    a = ear.stft_mag(c, NFFT)
    m = min(a.shape[1], ref.mag.shape[1])
    a, rm = a[:, :m], ref.mag[:, :m]
    bd = band_log(a, ref.freqs)[:, :m] - ref.bands[:, :m]
    for name, row in zip(BAND_NAMES, bd):
        f[name] = float(row.mean())
    f["level_db"] = float(20 * np.log10((np.sqrt(np.mean(lr ** 2)) + EPS) / (ref.rms + EPS)))
    f["tail_db"] = float(tail_energy(a) - ref.tail)
    lsd = np.sqrt(np.mean((20 * np.log10(a + 1e-5) - 20 * np.log10(rm + 1e-5)) ** 2, axis=0))
    f["frame_lsd_p50"], f["frame_lsd_p90"], f["frame_lsd_max"] = (float(np.percentile(lsd, 50)), float(np.percentile(lsd, 90)), float(lsd.max()))
    ca = ear.chroma(a, NFFT)
    cos = (ca * ref.chroma[:, :m]).sum(0) / (np.linalg.norm(ca, axis=0) * np.linalg.norm(ref.chroma[:, :m], axis=0) + 1e-18)
    f["chroma_p10"], f["chroma_mean"] = float(np.percentile(cos, 10)), float(cos.mean())
    hop_ms = (NFFT // 4) / SR * 1000
    lg, cs = lags(ref.flux[:m - 1], flux(a)[:m - 1])
    f["lag_abs_ms"] = float(np.mean(np.abs(lg)) * hop_ms) if lg else 0.0
    f["lag_std_ms"] = float(np.std(lg) * hop_ms) if lg else 0.0
    f["flux_corr"] = float(np.mean(cs)) if cs else 0.0
    st = stereo_stats(lr)
    for k, v in st.items():
        f[k] = float(v - ref.stereo[k])
    return {k: float(f[k]) for k in NAMES}


def vector(f):
    return np.array([f[k] for k in NAMES])
