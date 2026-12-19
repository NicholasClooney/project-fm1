"""Shared helpers for M23-1 part A. Paths are relative to the repo scratch dir."""
import os
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
# worktree is scratch/m23-1-a, so scratch/ is three levels up from tools/m23-1/analysis
SCRATCH = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
BGM = os.path.join(SCRATCH, "marinas-lab", "bgm80")
OUT = os.path.join(SCRATCH, "m23-1-out", "analysis")
SR = 22050


def load(name, seconds=None, start=0.0):
    """Return float stereo array (n, 2) in [-1, 1] from an 8-bit WAV."""
    sr, x = wavfile.read(os.path.join(BGM, name))
    if x.dtype == np.int16:
        x = x.astype(np.float64) / 256.0 + 128.0  # map to the 8-bit scale used below
    if sr != SR:
        from scipy.signal import resample_poly
        from math import gcd
        g = gcd(sr, SR)
        x = resample_poly(x.astype(np.float64), SR // g, sr // g, axis=0).astype(np.float64)
        x = (x - 128.0) / 128.0
        print('  (resampled %d -> %d)' % (sr, SR))
        a = int(start * SR); b = len(x) if seconds is None else a + int(seconds * SR)
        return x[a:b]
    x = (x.astype(np.float64) - 128.0) / 128.0
    a = int(start * sr)
    b = len(x) if seconds is None else a + int(seconds * sr)
    return x[a:b]


def save(path, x, sr=SR):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    x = np.clip(x, -1, 1)
    wavfile.write(path, sr, (x * 32767).astype(np.int16))
