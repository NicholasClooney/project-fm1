"""Shared helpers for the M23-1 G-vs-latest audit.

The Marinas lab code (branch m23-marinas) is exported read-only to scratch/m23-1-out/audit/lab as the
package `marinas_lab`. It is loaded on demand by `lab("<module>")` without touching sys.path or the
working directory, so importing any audit module has no side effects. Run as
`python -m tools.m23_1.audit.<stage>` from the repo root or a worktree. Output goes to `$M23_1_OUT/audit`
(default scratch/m23-1-out/audit); inputs (lab export, decoded reference pair) stay in the default place."""
from __future__ import annotations
import importlib
import importlib.util
import json
import sys
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy.io import wavfile

from .. import paths

SR = 44100                 # marinas_lab.render.SR, checked in lab()
ROOT = paths.find_root()
LAB = ROOT / "scratch/marinas-lab"
IN = ROOT / "scratch/m23-1-out/audit"      # inputs: lab export, ref/ (decoded G and latest)
OUT = paths.out_root() / "audit"           # outputs
CLIP = LAB / "f-baseline/reference/clip.wav"
G_PARAMS = LAB / "baseline-G/marinas-G1.params.json"
LIB = LAB / "archive/night-2026-12-19-0614/now/work2/library.json"
JOB_FINAL = LAB / "archive/night-2026-12-19-final-paused/night/jobs/marinas.json"
JOB_0614 = LAB / "archive/night-2026-12-19-0614/night/jobs/marinas.json"
USE = {"flute": [("lead-voice-c2", 1.0)], "bass": [("bass-sub-c1", 1.0), ("bass-synth-c2", .5)],
       "drum": [("drums-tonal-c2", 1.0)], "woodblock": [("drums-noisy-c0", 1.0)], "tone": [("other-pluck-c0", 1.0)]}
INSTS = tuple(USE)


@lru_cache(None)
def _load_package():
    pkg = IN / "lab/marinas_lab"
    if not (pkg / "__init__.py").exists():
        raise SystemExit(f"lab export missing: {pkg} (see docs/research/m23-1-g-vs-latest.md)")
    if "marinas_lab" not in sys.modules:
        spec = importlib.util.spec_from_file_location("marinas_lab", pkg / "__init__.py", submodule_search_locations=[str(pkg)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules["marinas_lab"] = mod
        spec.loader.exec_module(mod)
    assert importlib.import_module("marinas_lab.render").SR == SR
    return sys.modules["marinas_lab"]


def lab(sub):
    """A module of the exported lab, e.g. lab("score"), lab("fit"), lab("registry")."""
    _load_package()
    return importlib.import_module("marinas_lab." + sub)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) + 1e-12


def db(x):
    return float(20 * np.log10(x + 1e-12))


def g_params(i=1):
    g = json.loads(Path(str(G_PARAMS).replace("G1", f"G{i}")).read_text())
    return lab("params").TimbreParams(g["values"], g["gains"]), g.get("seed", 98)


def presets():
    P = lab("params").TimbreParams
    lib = json.loads(LIB.read_text())
    return {p["name"]: P(p["values"], p["gains"]) for v in lib.values() if v.get("status") == "ok" for p in v["presets"]}


def write(path, x, peak=None):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, SR, (32767 * np.clip(x, -1, 1)).astype(np.int16))
