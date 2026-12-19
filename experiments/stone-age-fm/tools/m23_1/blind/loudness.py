"""LUFS-ish loudness for loudness matching: ITU BS.1770 K-weighting, mean square, no gating."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter

TARGET_LUFS = -23.0


def read_wav(path):
    """Return float samples shaped (n, channels) in -1..1, and the sample rate."""
    rate, data = wavfile.read(path)
    if data.dtype == np.uint8:
        data = (data.astype(np.float64) - 128) / 128
    elif data.dtype.kind == "i":
        data = data.astype(np.float64) / np.iinfo(data.dtype).max
    else:
        data = data.astype(np.float64)
    return (data[:, None] if data.ndim == 1 else data), rate


def _k_filters(rate):
    """Shelf and high-pass biquads from the BS.1770 analog prototypes, valid at any rate."""
    f0, g, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = np.tan(np.pi * f0 / rate)
    vh = 10 ** (g / 20)
    vb = vh ** 0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = ([(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0],
             [1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    f0, q = 38.13547087602444, 0.5003270373238773
    k = np.tan(np.pi * f0 / rate)
    a0 = 1 + k / q + k * k
    high = ([1, -2, 1], [1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    return shelf, high


def lufs(samples, rate):
    """Ungated K-weighted loudness of float samples (n, channels); -inf for silence."""
    shelf, high = _k_filters(rate)
    total = 0.0
    for ch in range(samples.shape[1]):
        y = lfilter(*high, lfilter(*shelf, samples[:, ch]))
        total += float(np.mean(y * y))
    return -0.691 + 10 * np.log10(total) if total > 0 else float("-inf")


def gain_db_for(path, target=TARGET_LUFS):
    """Gain in dB that brings the file to the target loudness."""
    samples, rate = read_wav(path)
    level = lufs(samples, rate)
    return 0.0 if level == float("-inf") else round(target - level, 2)
