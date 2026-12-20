"""Stereo: decode the original and the stem as L/R at 22050 Hz, and render the layer in stereo.

The t0 ogg is 22050 Hz stereo already; the Demucs stem window is 44100 Hz stereo and is resampled.
The layer gets a pan (constant power, 0 = centre) for the dry signal and a reverb whose width sets how
decorrelated the left and right tails are (0 = the same tail in both, 1 = independent tails).
Measured on the t0 window (docs/technical/per-axis-scores.md): the other stem is much wider than the whole mix.
"""
import subprocess

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, resample_poly

from candidates import build as b
from candidates import space as sp


def resample_lr(x, sr, n=b.N):
    """(n, 2) or (n,) int/float samples at sr -> (2, n) float at b.SR (n=None keeps the whole length)."""
    x = x.astype(np.float64) / 32768.0 if x.dtype.kind == "i" else x.astype(np.float64)
    x = np.stack([x, x], 1) if x.ndim == 1 else x
    if sr != b.SR:
        g = np.gcd(sr, b.SR)
        x = resample_poly(x, b.SR // g, sr // g, axis=0)
    x = x.T
    if n is None:
        return x
    return np.pad(x, ((0, 0), (0, max(0, n - x.shape[1]))))[:, :n]


def load_stem_lr(path):
    sr, x = wavfile.read(path)
    return resample_lr(x, sr)


def window_lr(wav):
    """The t0 window (b.START, b.N) of a stereo wav at b.SR."""
    sr, x = wavfile.read(wav)
    assert sr == b.SR, sr
    return (x.astype(np.float64).T / 32768.0)[:, b.START:b.START + b.N]


def subprocess_decode(ogg, tmp):
    """ffmpeg decode keeping both channels at 22050 Hz (whole file)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ogg), "-ar", str(b.SR), str(tmp)], check=True)


def decode_lr(ogg, tmp):
    """The t0 window (b.START, b.N) of the ogg, both channels at 22050 Hz."""
    subprocess_decode(ogg, tmp)
    return window_lr(tmp)


def pan_gains(pan):
    a = (float(pan) + 1) * np.pi / 4
    return np.sqrt(2) * np.cos(a), np.sqrt(2) * np.sin(a)


def stereo_space(dry, rt60, wet, width, pan, sr=b.SR):
    """Mono dry layer -> (2, n): panned dry plus a hall tail per channel (wet RMS = wet x dry RMS per channel)."""
    gl, gr = pan_gains(pan)
    rms = np.sqrt(np.mean(dry ** 2)) + 1e-12
    out = np.stack([dry * gl, dry * gr])
    if wet > 1e-3:
        ir_a, ir_b = sp.reverb_ir(sr, rt60, 0.0, 0.0, seed=0), sp.reverb_ir(sr, rt60, 0.0, 0.0, seed=1)
        for ch, ir in enumerate((ir_a, (1 - width) * ir_a + width * ir_b)):
            w = fftconvolve(dry, ir)[:len(dry)]
            out[ch] = out[ch] + w * (wet * rms / (np.sqrt(np.mean(w ** 2)) + 1e-12))
    return out
