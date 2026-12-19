"""Shared helpers for the M23-1 G-vs-latest audit.

Imports the Marinas lab code (branch m23-marinas, exported read-only to scratch/m23-1-out/audit/lab as
the package `marinas_lab`). Paths are relative to the repo root; run from there."""
from __future__ import annotations
import json, os, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

def _root():
    """The main checkout (holds the git-ignored scratch/ data); worktrees under it do not."""
    for d in (Path.cwd(), *Path.cwd().parents):
        if (d / "scratch/marinas-lab/f-baseline").exists():
            return d
    return Path.cwd()


os.chdir(_root())          # every path below is relative to that root
sys.path.insert(0, "scratch/m23-1-out/audit/lab")
from marinas_lab import score as S                      # noqa: E402
from marinas_lab.fit import load_ref, fmetric           # noqa: E402
from marinas_lab.marinas_score import marinas_score     # noqa: E402
from marinas_lab.params import TimbreParams             # noqa: E402
from marinas_lab.render import Renderer, SR             # noqa: E402

LAB = Path("scratch/marinas-lab")
CLIP = LAB / "f-baseline/reference/clip.wav"
G_PARAMS = LAB / "baseline-G/marinas-G1.params.json"
LIB = LAB / "archive/night-2026-12-19-0614/now/work2/library.json"
JOB_FINAL = LAB / "archive/night-2026-12-19-final-paused/night/jobs/marinas.json"
JOB_0614 = LAB / "archive/night-2026-12-19-0614/night/jobs/marinas.json"
OUT = Path("scratch/m23-1-out/audit")
USE = {"flute": [("lead-voice-c2", 1.0)], "bass": [("bass-sub-c1", 1.0), ("bass-synth-c2", .5)],
       "drum": [("drums-tonal-c2", 1.0)], "woodblock": [("drums-noisy-c0", 1.0)], "tone": [("other-pluck-c0", 1.0)]}
INSTS = tuple(USE)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) + 1e-12


def db(x):
    return float(20 * np.log10(x + 1e-12))


def g_params(i=1):
    g = json.loads(Path(str(G_PARAMS).replace("G1", f"G{i}")).read_text())
    return TimbreParams(g["values"], g["gains"]), g.get("seed", 98)


def presets():
    lib = json.loads(LIB.read_text())
    return {p["name"]: TimbreParams(p["values"], p["gains"]) for v in lib.values() if v.get("status") == "ok" for p in v["presets"]}


def write(path, x, peak=None):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, SR, (32767 * np.clip(x, -1, 1)).astype(np.int16))
