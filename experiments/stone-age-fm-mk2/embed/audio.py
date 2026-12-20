"""Load a wav as mono float32 at a target sample rate."""
import numpy as np
import soundfile as sf
from scipy import signal


def load_mono(path, sr):
    x, rate = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if rate != sr:
        g = int(np.gcd(int(rate), int(sr)))
        x = signal.resample_poly(x, int(sr) // g, int(rate) // g).astype(np.float32)
    return x
