"""Small WAV loader: mono float32, optional 2x decimation. Stems are 44.1 kHz 16-bit stereo."""
from __future__ import annotations
import wave
import numpy as np
from scipy.signal import resample_poly


def load_mono(path, target_sr: int | None = None):
    """Return (samples float32 in [-1,1], sample rate). Averages channels."""
    with wave.open(str(path), "rb") as w:
        sr, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if width == 2:
        x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0
    elif width == 1:
        x = (np.frombuffer(raw, "u1").astype(np.float32) - 128.0) / 128.0
    elif width == 4:
        x = np.frombuffer(raw, "<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"unsupported sample width {width}")
    x = x.reshape(-1, ch).mean(axis=1)
    if target_sr and target_sr != sr:
        from math import gcd
        g = gcd(sr, target_sr)
        x = resample_poly(x, target_sr // g, sr // g).astype(np.float32)
        sr = target_sr
    return x, sr
