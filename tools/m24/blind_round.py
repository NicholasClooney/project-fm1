"""Build blind round 4 (original vs G+hybrid vs four layered-hit renders) for the blind-listening page.

    scratch/marinas-lab/venv/bin/python -m tools.m24.blind_round [--renders DIR] [--out DIR] [--private DIR] [--seed N]

Serve with `python -m tools.m23_1.blind.server --manifest <out>/manifest.json --host 0.0.0.0 --port 8241`.

The served dir holds only opaque files (`ref.wav`, `s1.wav` ...) and a manifest with opaque ids. The mapping
`s1 -> candidate name` is written to the private dir (outside the served dir) and must not be read before the
user's verdict. Loudness is verified, not changed: every render must sit within TOL_DB of the original.
"""
import argparse
import json
import random
import shutil
from pathlib import Path

from tools.m23_1.blind import loudness
from tools.m24 import paths

REFERENCE = "original"
CANDIDATES = ["ghybrid", "m24-v1-click-body", "m24-v2-click-body-sub", "m24-v3-full-stack",
              "m24-v4-full-stack-accent"]
HITS = [1.768, 2.377, 4.218, 4.825, 6.666, 7.274, 9.115]   # clip time of the 7 hits
PRE, POST = 0.1, 0.5
TOL_DB = 0.1


def loops(hits=HITS, duration=9.7):
    return [{"start": round(max(0.0, t - PRE), 3), "end": round(min(duration, t + POST), 3)} for t in hits]


def check_loudness(renders, names, tol=TOL_DB):
    """LUFS of each file; raises if any differs from the reference by more than tol dB."""
    lv = {}
    for n in names:
        x, rate = loudness.read_wav(Path(renders) / f"{n}.wav")
        lv[n] = loudness.lufs(x, rate)
    ref = lv[REFERENCE]
    bad = {n: v - ref for n, v in lv.items() if abs(v - ref) > tol}
    if bad:
        raise ValueError(f"loudness mismatch vs {REFERENCE} (dB): {bad}")
    return lv


def build(renders, out, private, seed=None, candidates=CANDIDATES, hits=HITS):
    renders, out, private = Path(renders), Path(out), Path(private)
    levels = check_loudness(renders, [REFERENCE, *candidates])
    order = list(candidates)
    random.Random(seed).shuffle(order)
    out.mkdir(parents=True, exist_ok=True)
    private.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(renders / f"{REFERENCE}.wav", out / "ref.wav")
    mapping = {}
    for i, name in enumerate(order, 1):
        shutil.copyfile(renders / f"{name}.wav", out / f"s{i}.wav")
        mapping[f"s{i}"] = name
    ls = loops(hits)
    manifest = {"reference": {"file": "ref.wav"},
                "candidates": [{"id": k, "file": f"{k}.wav"} for k in mapping],
                "loop": ls[0], "loops": ls}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (private / "mapping.json").write_text(json.dumps({"mapping": mapping, "lufs": levels}, indent=2))
    return manifest


def main(argv=None):
    root = paths.out_root()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--renders", default=str(root / "renders"))
    ap.add_argument("--out", default=str(root / "blind-4"))
    ap.add_argument("--private", default=str(root / "blind-4-private"))
    ap.add_argument("--seed", type=int)
    a = ap.parse_args(argv)
    build(a.renders, a.out, a.private, a.seed)
    print(f"built {a.out} (mapping kept in the private dir, not printed)")


if __name__ == "__main__":
    main()
