"""Load the source tracks and find the percussion hits by template matching. Everything returned is `extracted`."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, correlate, find_peaks, sosfilt, sosfiltfilt

from .. import paths

SR = paths.SR_FILE
FIRST_HIT = 0.014       # start of the template window on the first hit (s, track time)
TPL_LEN = 0.1


def load(name="sabgm_t0.wav"):
    """Stereo float array in [-1, 1] (n, 2) and the sample rate. 8-bit files are unsigned, 16-bit signed."""
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sr, x = wavfile.read(paths.track(name))
    x = (x.astype(np.float64) - 128) / 128 if x.dtype == np.uint8 else x.astype(np.float64) / 32768
    return x, sr


def hp(x, f=300, sr=SR, zero_phase=True):
    sos = butter(4, f / (sr / 2), "high", output="sos")
    return sosfiltfilt(sos, x) if zero_phase else sosfilt(sos, x)


def bandpass(x, lo, hi, sr=SR, order=4):
    return sosfiltfilt(butter(order, [lo / (sr / 2), hi / (sr / 2)], "band", output="sos"), x)


def lowpass(x, f, sr=SR, order=4):
    return sosfiltfilt(butter(order, f / (sr / 2), "low", output="sos"), x)


def ncc_track(x, tpl):
    """Sliding normalised cross-correlation of a (zero-mean) template over x."""
    n = len(tpl)
    c = correlate(x, tpl, "valid", method="fft")
    e = np.sqrt(correlate(x ** 2, np.ones(n), "valid", method="fft").clip(1e-12))
    return c / (e * np.sqrt((tpl ** 2).sum()))


def first_hit_template(sr=SR):
    """Above-300 Hz right channel of the first hit of `sabgm_t0` (0.1 s), the template for every match."""
    x, _ = load("sabgm_t0.wav")
    s = hp(x[:, 1], 300, sr)
    i0 = int(round(FIRST_HIT * sr))
    t = s[i0:i0 + int(TPL_LEN * sr)]
    return t - t.mean()


def find_hits(x, sr=SR, tpl_start=FIRST_HIT, t_max=10.5, height=0.5, tpl=None):
    """Hit window starts (s) by matching the above-300 Hz right channel against the first hit. Returns (times, ncc)."""
    s = hp(x[:, 1], 300, sr)
    n = int(TPL_LEN * sr)
    if tpl is None:
        i0 = int(round(tpl_start * sr))
        tpl = s[i0:i0 + n] - s[i0:i0 + n].mean()
    seg = s[:int(t_max * sr)]
    c = ncc_track(seg, tpl)
    pk, _ = find_peaks(c, height=height, distance=int(0.1 * sr))
    # refine to the sample (the peak is already integer); report time and score
    return np.array([p / sr for p in pk]), np.array([c[p] for p in pk])


def click_onset(x, t0, sr=SR, span=(-0.01, 0.04)):
    """Time (s) where the 1 ms smoothed |above-300 Hz| first reaches 25 % of its peak, searched around t0."""
    s = np.abs(hp(x, 300, sr))
    a, b = int((t0 + span[0]) * sr), int((t0 + span[1]) * sr)
    e = np.convolve(s[a:b], np.ones(int(0.001 * sr) or 1) / (int(0.001 * sr) or 1), "same")
    return (a + int(np.argmax(e >= 0.25 * e.max()))) / sr
