"""Marinas (handoff clip transcription) played with the latest best class presets, plus the original, at equal loudness.

    nice -n 19 ../../scratch/marinas-lab/venv/bin/python -m tools.marinas.marinas_latest LIBRARY.json G_PARAMS.json OUT_DIR
Each instrument uses its class preset (flute->lead-voice, bass->bass-sub + bass-synth, drum->drums-tonal,
woodblock->drums-noisy, tone->other-pluck), balanced to that instrument's level in the G render. Score + params + seed only.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from .fit import load_ref
from .marinas_score import marinas_score
from .night import CLIP
from .params import TimbreParams
from .render import Renderer, SR

USE = {"flute": [("lead-voice-c2", 1.0)], "bass": [("bass-sub-c1", 1.0), ("bass-synth-c2", .5)],
       "drum": [("drums-tonal-c2", 1.0)], "woodblock": [("drums-noisy-c0", 1.0)], "tone": [("other-pluck-c0", 1.0)]}


def rms(x):
    return float(np.sqrt(np.mean(x ** 2))) + 1e-12


def main(lib_path, g_path, out, seconds=20.0):
    lib = json.loads(Path(lib_path).read_text())
    presets = {p["name"]: p for v in lib.values() if v.get("status") == "ok" for p in v["presets"]}
    g = json.loads(Path(g_path).read_text()); gp = TimbreParams(g["values"], g["gains"])
    sc, r = marinas_score(), Renderer()
    mix = np.zeros(round(sc.length * SR))
    for inst, uses in USE.items():
        sub = sc.for_instrument(inst)
        if not sub.notes:
            continue
        target = rms(r.render(sub, gp, None, g["seed"]))
        ys = [w * r.render(sub, TimbreParams(presets[n]["values"], presets[n]["gains"]), None, g["seed"]) for n, w in uses]
        y = sum(ys); y = y * target / rms(y)
        mix[:len(y)] += y
    ref = load_ref(CLIP)
    n = min(len(mix), len(ref), round(seconds * SR))
    mix, ref = mix[:n], ref[:n]
    mix = mix * rms(ref) / rms(mix)
    k = 0.89 / max(np.abs(mix).max(), np.abs(ref).max())      # common gain keeps the pair equal
    for name, x in (("marinas-latest-20s", mix * k), ("marinas-original-20s", ref * k)):
        wavfile.write(Path(out) / f"{name}.wav", SR, (x * 32767).astype(np.int16))


if __name__ == "__main__":
    main(*sys.argv[1:4])
