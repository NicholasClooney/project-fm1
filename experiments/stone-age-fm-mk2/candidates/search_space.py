"""Search reverb and delay parameters for the high layer after the dry fit (cached, resumable).

    uv run python -m candidates.search_space [--minutes 5] [--fm1-only] [--tag NAME]

The dry layer (voice and notes fixed) is rendered once; every point applies the space, refits the
gain on the high-band energy, and scores anchor + layer against the original window with the
same objective as candidates.search (a distance, lower is closer; never "% restored").
Evaluations are appended to scratch/search_space/<tag>.jsonl, keyed by the parameters.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import build as b
from . import search as s
from . import space as sp

OUT = b.MK2 / "scratch" / "search_space"


def evaluate(p, dry, anchor, target, mask, scorer):
    wet = sp.apply_space(dry, p)
    g = sp.level_gain(wet, target, mask)
    sc = scorer.score(anchor + g * wet)
    return dict(gain=g, **sc)


def mutate(p, rng, sigma, free_only):
    q = dict(p)
    for k, (lo, hi) in sp.PARAM_RANGES.items():
        if free_only and k not in sp.FM1_FREE:
            continue
        if rng.random() < 0.5:
            q[k] = q[k] + rng.normal() * sigma * (hi - lo)
    return sp.clip_params(q, free_only)


def load(path):
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            out[sp.key_of(r["params"])] = r
    return out


def run(ctx, tag, minutes, free_only, seed=1, clock=time.monotonic):
    """ctx: dict(dry, anchor, target, mask, scorer). Returns the sorted evaluations."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{tag}.jsonl"
    cache = load(path)
    rng = np.random.default_rng(seed + len(cache))
    t0 = clock()

    def ev(p):
        k = sp.key_of(p)
        if k not in cache:
            cache[k] = dict(params=p, **evaluate(p, **ctx))
            with path.open("a") as f:
                f.write(json.dumps(cache[k]) + "\n")
        return cache[k]

    ev(sp.clip_params(sp.DRY, free_only))
    while clock() - t0 < minutes * 60 or len(cache) < 60:
        if len(cache) < 120:
            p = sp.clip_params({k: rng.uniform(lo, hi) for k, (lo, hi) in sp.PARAM_RANGES.items()}, free_only)
        else:
            top = sorted(cache.values(), key=lambda r: r["loss"])[:8]
            p = mutate(top[int(rng.integers(len(top)))]["params"], rng, 0.2, free_only)
        ev(p)
    return sorted(cache.values(), key=lambda r: r["loss"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--minutes", type=float, default=5)
    ap.add_argument("--fm1-only", action="store_true")
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()
    from . import build_round4 as r4
    ctx = r4.context()
    res = run(ctx, a.tag or ("fm1" if a.fm1_only else "free"), a.minutes, a.fm1_only)
    for r in res[:3]:
        print(round(r["loss"], 3), round(r["gain"], 3), r["params"])


if __name__ == "__main__":
    main()
