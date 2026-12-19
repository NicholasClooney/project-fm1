"""Tempo, meter and beat regularity per track with beat_this (replaces librosa tempo).

Run in the torch venv, from experiments/stone-age-fm (the shared data is in the root scratch/, so use ../../scratch/...):
    ../fm1-venvs/torch312/bin/python -I tools/beats_beat_this.py ../../scratch/stoneage/*.wav

Writes scratch/beats.json (aggregates only: no beat times).
"""
import json
import sys
from pathlib import Path

import numpy as np
from beat_this.inference import File2Beats


def summarize(beats, downbeats):
    if len(beats) < 4:
        return {"beats": int(len(beats))}
    ibi = np.diff(beats)
    bpm = 60 / np.median(ibi)
    per_bar = [int(((beats >= a) & (beats < b)).sum()) for a, b in zip(downbeats, downbeats[1:])]
    meter = max(set(per_bar), key=per_bar.count) if per_bar else None
    return {
        "bpm": round(float(bpm), 1),
        "beat_irregularity": round(float(np.std(ibi) / np.mean(ibi)), 3),
        "beats_per_bar": meter,
        "bars": int(len(downbeats)),
    }


def main(paths):
    f2b = File2Beats(device="cpu", dbn=False)
    out = {}
    for p in paths:
        beats, downbeats = f2b(p)
        out[Path(p).stem] = summarize(np.asarray(beats), np.asarray(downbeats))
        print(Path(p).stem, out[Path(p).stem], flush=True)
    Path("scratch/beats.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
