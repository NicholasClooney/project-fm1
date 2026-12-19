"""Several separate metrics for comparing a rendered hit with the reference hit (mono, 22.05 kHz).

Each metric is reported on its own. None of them is a success criterion; ears decide.
"""
import numpy as np
from scipy import signal

SR = 22050
BANDS = [(0, 130), (130, 300), (300, 700), (700, 1500), (1500, 3000), (3000, 6000), (6000, 11000)]


def _stft(x, n):
    f, t, S = signal.stft(x, SR, nperseg=n, noverlap=n * 3 // 4, boundary=None, padded=False)
    return f, t, np.abs(S)


def stft_db(x, ref, sizes=(128, 256, 512)):
    """Mean abs log-magnitude difference (dB) per STFT size, floor 70 dB under the reference peak."""
    peak = np.abs(ref).max()
    out = {}
    for n in sizes:
        _, _, A = _stft(x / peak, n)
        _, _, B = _stft(ref / peak, n)
        fl = B.max() * 10 ** (-70 / 20)
        out[n] = float(np.mean(np.abs(20 * np.log10(np.maximum(A, fl)) - 20 * np.log10(np.maximum(B, fl)))))
    return out


def band_db(x, ref, weights=None, frames=None):
    """Band energy envelopes (dB, 256 FFT) per band: mean abs error per band."""
    f, t, A = _stft(x, 256)
    _, _, B = _stft(ref, 256)
    errs = []
    fl = (B ** 2).max() * 1e-8
    for lo, hi in BANDS:
        m = (f >= lo) & (f < hi)
        ea = 10 * np.log10(np.maximum((A[m] ** 2).sum(0), fl))
        eb = 10 * np.log10(np.maximum((B[m] ** 2).sum(0), fl))
        d = np.abs(ea - eb)
        if frames is not None:
            d = d[frames(t)]
        errs.append(float(d.mean()))
    return errs


def centroid_oct(x, ref):
    f, t, A = _stft(x, 256)
    _, _, B = _stft(ref, 256)
    c = lambda S: (f[:, None] * S ** 2).sum(0) / ((S ** 2).sum(0) + 1e-12)
    ca, cb = np.maximum(c(A), 20), np.maximum(c(B), 20)
    w = (B ** 2).sum(0)
    w = w / w.sum()
    return float((np.abs(np.log2(ca / cb)) * w).sum())


def sub_pitch(x):
    """Median instantaneous frequency (Hz) of the <200 Hz part between 20 and 90 ms."""
    sos = signal.butter(4, 200, "low", fs=SR, output="sos")
    ph = np.unwrap(np.angle(signal.hilbert(signal.sosfiltfilt(sos, x))))
    f = np.gradient(ph) / (2 * np.pi) * SR
    return float(np.median(f[int(0.02 * SR):int(0.09 * SR)]))


def timing(x):
    """Onset (first 10% of peak of the smoothed envelope), time to peak, and -20 dB fall time, in ms."""
    e = signal.sosfiltfilt(signal.butter(2, 200, "low", fs=SR, output="sos"), np.abs(x))
    pk = e.max()
    on = np.argmax(e > 0.1 * pk)
    ip = int(np.argmax(e))
    after = np.where(e[ip:] < 0.1 * pk)[0]
    fall = (ip + after[0]) if len(after) else len(x)
    return {"onset_ms": on / SR * 1e3, "peak_ms": ip / SR * 1e3, "fall20_ms": fall / SR * 1e3}


def band_t20(x):
    """Per band: ms from the band's peak until it falls 20 dB."""
    f, t, A = _stft(x, 256)
    out = []
    for lo, hi in BANDS:
        m = (f >= lo) & (f < hi)
        e = 10 * np.log10((A[m] ** 2).sum(0) + 1e-14)
        i = int(np.argmax(e))
        k = np.where(e[i:] < e[i] - 20)[0]
        out.append(float((t[i + k[0]] - t[i]) * 1e3) if len(k) else float((t[-1] - t[i]) * 1e3))
    return out


def level(x, ref):
    rms = lambda y: 20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-12)
    cr = lambda y: 20 * np.log10(np.abs(y).max() / (np.sqrt((y ** 2).mean()) + 1e-12))
    return {"rms_db_diff": float(rms(x) - rms(ref)), "crest_db_diff": float(cr(x) - cr(ref))}


def copy_check(x, ref):
    """Max normalised cross-correlation of the >300 Hz parts. Low means no waveform copy."""
    hp = signal.butter(4, 300, "high", fs=SR, output="sos")  # the sub is a plain sine, so check above it
    x, ref = signal.sosfilt(hp, x), signal.sosfilt(hp, ref)
    c = signal.correlate(ref, x, "full")
    return float(np.abs(c).max() / (np.linalg.norm(x) * np.linalg.norm(ref) + 1e-12))


def report(x, ref):
    return {"stft_db": stft_db(x, ref), "band_db": band_db(x, ref), "centroid_oct": centroid_oct(x, ref),
            "sub_hz": sub_pitch(x), "sub_hz_ref": sub_pitch(ref), "timing": timing(x), "timing_ref": timing(ref),
            "t20_ms": band_t20(x), "t20_ms_ref": band_t20(ref), **level(x, ref), "waveform_xcorr": copy_check(x, ref)}


def fit_loss(x, ref, w):
    """Weighted blend used only to steer the optimiser. w sets the version's character."""
    s = np.mean(list(stft_db(x, ref).values()))
    early = lambda t: t < 0.045
    b = np.array(band_db(x, ref))
    be = np.array(band_db(x, ref, frames=early))
    bw = np.array(w["band_w"])
    lv = abs(level(x, ref)["rms_db_diff"])
    return (w["stft"] * s + np.dot(bw, b) / bw.sum() + w["early"] * np.dot(bw, be) / bw.sum()
            + w["cent"] * 10 * centroid_oct(x, ref) + 0.5 * lv)
