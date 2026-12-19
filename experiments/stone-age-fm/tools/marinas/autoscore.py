"""Rough automatic transcription of a stem excerpt into a Score for the registry instruments.

Exploration only: onsets from spectral flux, pitch from a harmonic-sum estimate on the onset
segment. Notes whose pitch estimate is weak are `confirmed=False`, so fits down-weight them.
Class -> instrument: bass-* -> bass, drums-noisy -> woodblock, drums-tonal -> drum,
other-pluck -> tone, other-sustain / lead-voice -> flute (flute-F is the baseline preset; the flute timbre is searched).
"""
from __future__ import annotations
import numpy as np
from .events import Note, Score, hz_to_midi

CLASS_INSTRUMENT = {"bass-sub": "bass", "bass-synth": "bass", "drums-noisy": "woodblock", "drums-tonal": "drum",
                    "other-pluck": "tone", "other-sustain": "flute", "lead-voice": "flute"}
N_FFT, HOP = 2048, 512


def _stft(x):
    n = 1 + max(0, (len(x) - N_FFT) // HOP)
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    return np.abs(np.fft.rfft(x[idx] * np.hanning(N_FFT), axis=1))


def onsets(x, sr, min_gap=0.06):
    mag = _stft(x)
    flux = np.maximum(0, np.diff(np.log1p(30 * mag), axis=0)).sum(axis=1)
    if len(flux) < 4:
        return []
    thr = np.median(flux) + 1.0 * flux.std()
    out, last = [], -1e9
    if np.abs(x[: int(0.05 * sr)]).max() > 0.2 * (np.abs(x).max() + 1e-9):
        out.append(0.0); last = 0.0
    for i in range(1, len(flux) - 1):
        if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]:
            t = (i + 1) * HOP / sr
            if t - last >= min_gap:
                out.append(t); last = t
    return out


def estimate_pitch(seg, sr, fmin=35.0, fmax=1500.0):
    """(hz, confidence 0..1) by harmonic summation on the mean spectrum of `seg`."""
    if len(seg) < 512:
        return 0.0, 0.0
    n = 8192
    s = np.abs(np.fft.rfft(seg[:n] * np.hanning(min(len(seg), n)), n))
    fr = np.fft.rfftfreq(n, 1 / sr)
    cand = np.geomspace(fmin, fmax, 400)
    sal = np.array([sum(np.interp(h * f, fr, s) / h ** .5 for h in range(1, 6)) for f in cand])
    k = int(np.argmax(sal))
    conf = float((sal[k] - np.median(sal)) / (sal[k] + 1e-9))
    return float(cand[k]), float(np.clip(conf, 0, 1))


def autoscore(x, sr, cls: str, conf_min=0.55) -> Score:
    inst = CLASS_INSTRUMENT[cls]
    ons = onsets(x, sr)
    length = len(x) / sr
    peak = np.abs(x).max() + 1e-9
    notes = []
    for i, t in enumerate(ons):
        t1 = ons[i + 1] if i + 1 < len(ons) else length
        seg = x[int(t * sr): int(min(t1, t + 0.4) * sr)]
        if len(seg) < 256:
            continue
        hz, conf = estimate_pitch(seg, sr, *((35.0, 400.0) if inst == "bass" else (60.0, 1500.0)))
        if hz <= 0:
            continue
        vel = float(np.clip(np.abs(seg).max() / peak, 0.02, 1.0))
        dur = float(min(max(t1 - t, 0.05), 2.0)) if inst in ("bass", "flute") else 0.05
        notes.append(Note(inst, hz_to_midi(hz), t, dur, vel * (0.26 if inst != "flute" else 1.0), conf >= conf_min))
    return Score(tuple(notes), length)
