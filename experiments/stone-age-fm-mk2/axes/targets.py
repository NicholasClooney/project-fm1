"""Timbre against averaged single notes (see docs/technical/timbre-targets.md) instead of the Demucs stem.

Targets: a folder of note<MIDI>.wav (stereo, 22050 Hz, 0.6 s, starting 10 ms before the onset, level not
meaningful) plus index.json with a grade per pitch (good, weak, none, low-support). The score is the same
shape distance as axes.scores.score_timbre (48 band log spectrum, each note's own mean level removed, mean abs
dB), computed on a single dry note of the candidate voice per pitch. Provenance is returned with the result:
the folder, the grade used and the pitches. Targets are averages across tracks, so they may not be t0's own
instrument (held-out t0 notes correlate only 0.2 to 0.3 with them).
"""
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from candidates import build as b
from candidates import search as s

from . import scores as sc

ONSET_S = 0.01   # targets start 10 ms before the onset
SPAN = (0.06, 0.55)  # seconds from the file start used for the shape (after the attack click, before the end)
GRADES = ("good", "weak")


def load_index(folder):
    return json.loads((Path(folder) / "index.json").read_text())


def pitches(folder, grades=("good",)):
    return sorted(int(k) for k, v in load_index(folder)["notes"].items() if v.get("grade") in grades)


def span_shape(x):
    """(shape, valid) of the mono signal x (from file start) over SPAN."""
    db, t, _ = sc.spec_db(x)
    idx = np.nonzero((t >= SPAN[0]) & (t <= SPAN[1]))[0]
    return sc.shape(db[idx])


def target_shape(folder, pitch):
    sr, x = wavfile.read(Path(folder) / f"note{pitch}.wav")
    x = x.astype(np.float64)
    return span_shape(x.mean(1) if x.ndim == 2 else x)


def render_note(voice_params, pitch, emu_render=b.emu_render):
    """One dry note of the voice, as a signal that starts like the targets (onset at ONSET_S)."""
    n = [(round(ONSET_S * b.TICKS_PER_SEC), pitch, round(0.6 * b.TICKS_PER_SEC), 90)]
    if isinstance(voice_params, (bytes, bytearray)):  # a raw 155-byte VCED voice (factory bank), note held as written
        return emu_render(n, bytes(voice_params), 1.0, b.SECONDS)
    return emu_render(n, s.make_voice(voice_params), voice_params["air_dur"], b.SECONDS)


def timbre_distance(voice_params, folder, grades=("good",), render=render_note):
    """Mean abs dB shape distance over the pitches of the given grades, plus provenance and per-pitch values."""
    per = {}
    for p in pitches(folder, grades):
        t_shape, ok = target_shape(folder, p)
        v, _ = span_shape(render(voice_params, p))
        v = v - v[ok].mean()
        per[p] = float(np.abs(v[ok] - t_shape[ok]).mean())
    mean = float(np.mean(list(per.values()))) if per else float("nan")
    return dict(distance=mean, per_pitch=per, provenance=dict(folder=str(folder), grades=list(grades),
                                                            pitches=sorted(per)))
