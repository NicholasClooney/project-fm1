"""Marinas F/G blind equal-loudness A/B page generator.

    python -m tools.marinas.ab_marinas --out ../../scratch/marinas-lab/ab/fg1 \
        --cand F=path/F.wav --cand G=path/G.wav [--ref reference.wav] [--segment 0:8 --segment 8:16] [--seed 1]

One trial per segment (seconds, `start:end`; default whole clip). Writes the page under --out, the key
next to it (`<out>-key.json`) and `<out>-scores.json` (six-axis scores of each candidate vs --ref, not
shown to the listener). Audio stays under scratch/.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import blindab, score
from .blindab import _load

SR = 44100


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cand", action="append", required=True, help="ID=path.wav (repeat)")
    ap.add_argument("--ref")
    ap.add_argument("--segment", action="append", default=[], help="start:end seconds")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--title", default="Marinas blind A/B")
    a = ap.parse_args(argv)
    cands = {c.split("=", 1)[0]: _load(c.split("=", 1)[1], SR) for c in a.cand}
    ref = _load(a.ref, SR) if a.ref else None
    segs = [tuple(None if v == "" else float(v) for v in s.split(":")) for s in a.segment] or [(0.0, None)]
    trials, scores = [], {}
    for i, (t0, t1) in enumerate(segs, 1):
        def cut(x):
            return x[int(t0 * SR):None if t1 is None else int(t1 * SR)]
        name = f"seg{i}[{t0}:{t1}]"
        trials.append({"name": name, "candidates": {k: cut(v) for k, v in cands.items()},
                       **({"reference": cut(ref)} if ref is not None else {})})
        if ref is not None:
            scores[name] = {k: score.score(cut(ref), cut(v), SR) for k, v in cands.items()}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    key = blindab.build_set(out, trials, sr=SR, seed=a.seed, title=a.title)
    (out.parent / (out.name + "-scores.json")).write_text(json.dumps(scores, indent=2))
    print(f"page: {out}/index.html  key: {out}-key.json  scores: {out}-scores.json")
    return key


if __name__ == "__main__":
    main()
