"""Transcription match of a layer against the stem: the real notes score (basic-pitch on both).

The search uses a cheap chroma and onset proxy; this runs basic-pitch (the isolated venv of
tools/run_stems.py, offline) on the rendered layer and compares its notes to the stem's own
transcription (other_raw_notes.json for the fit window). Onset tolerance 80 ms.
Reported as precision, recall and F1 for: onset only, pitch class, exact pitch, and exact pitch allowing
an octave error. Dry-range 'other' notes have octave ambiguity (53/65, 55/67 in the brief), so the
octave-tolerant F1 is the fair one for them; V7 Hands and Low are triggers, not pitches, and are not scored.
"""
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from candidates import build as b
from tools import crosscheck as cc
from tools import midi_io
from tools import run_stems

TOL = 0.08


def octave_same(e, r):
    d = abs(e["midi"] - r["midi"])
    return d % 12 == 0 and d <= 24


def compare(est, ref, tol=TOL):
    out = cc.score(est, ref, tol)
    out["octave_tolerant"] = cc.prf(cc.match_count(est, ref, tol, octave_same), len(est), len(ref))
    return out


def run_basic_pitch(wav, work, runner=subprocess.run):
    """Notes [{start_s, dur_s, midi, vel}] of a wav, via the basic-pitch venv."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    runner([str(run_stems.TOOLS / "bp-venv/bin/basic-pitch"), str(work), str(wav)], check=True, env=run_stems.tool_env())
    mid = next(work.glob("*_basic_pitch.mid"))
    return sorted((n for ns in midi_io.read_notes(mid).values() for n in ns), key=lambda n: n["start_s"])


def transcription_match(layer, ref_notes, work=None, runner=subprocess.run, tol=TOL):
    """layer: mono or (2, n) samples at b.SR. Returns compare() of its transcription against ref_notes."""
    x = layer.mean(0) if np.ndim(layer) == 2 else layer
    with tempfile.TemporaryDirectory(dir=work) as d:
        wav = Path(d) / "layer.wav"
        wavfile.write(wav, b.SR, (np.clip(x / (np.abs(x).max() + 1e-9) * 0.9, -1, 1) * 32767).astype(np.int16))
        est = run_basic_pitch(wav, Path(d) / "out", runner)
    return compare(est, ref_notes, tol), est
