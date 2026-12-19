"""Reference hit loading and shared analysis helpers for the D synth models."""
import numpy as np
from scipy.io import wavfile
from scipy import signal

import os

# From the repo root the output root is scratch/m23-1-out; from a scratch/ worktree it is ../m23-1-out.
OUT_ROOT = "scratch/m23-1-out" if os.path.isdir("scratch/m23-1-out") else "../m23-1-out"
REF_DIR = OUT_ROOT + "/analysis/first_hit/"
SR = 22050


def load_ref(name="hit1_raw_stereo_extracted.wav", d=REF_DIR):
    r, x = wavfile.read(d + name)
    x = x.astype(float) / 32768.0
    return r, x


def mono(x):
    return x.mean(1) if x.ndim > 1 else x


def band_env(x, r, lo, hi, win_ms=4.0):
    sos = signal.butter(4, [lo, hi], "band", fs=r, output="sos") if lo > 0 else signal.butter(4, hi, "low", fs=r, output="sos")
    y = signal.sosfiltfilt(sos, x)
    h = max(1, int(r * win_ms / 1000))
    n = len(y) // h
    return np.sqrt((y[: n * h].reshape(n, h) ** 2).mean(1))
