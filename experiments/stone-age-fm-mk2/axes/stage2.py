"""Stage 2 of the dry-first fit: freeze a fitted dry voice and search only the space (rt60, wet, gain, pan, width).

    uv run python -m axes.stage2 --dryfit scratch/axes/dryfit2.jsonl [--n 4000] [--workers 8]

Takes the best voice by train distance of an axes.dryfit cache, scores N random and then mutated space settings on the
four axes (axes.search.evaluate), and writes scratch/axes/stage2.jsonl plus the Pareto set. The voice stays what the
single-note partial fit made it; only space and level move.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import pareto, params as pm, search as ax
from . import scores as sc

SPACE_KEYS = ("rt60", "wet", "gain_db", "pan", "width")


def space_points(voice, rng, n):
    pts = []
    for _ in range(n):
        q = {**voice, **{k: rng.uniform(pm.EXTRA[k][0], pm.EXTRA[k][1]) for k in SPACE_KEYS}}
        pts.append(pm.clip(q))
    return pts


def refine(voice, rows, rng, n, sigma=0.1):
    """Mutate only the space keys of the best rows."""
    out = []
    for _ in range(n):
        p = dict(rows[int(rng.integers(len(rows)))]["params"])
        for k in SPACE_KEYS:
            lo, hi = pm.EXTRA[k][:2]
            p[k] = p[k] + rng.normal() * sigma * (hi - lo)
        out.append(pm.clip({**voice, **{k: p[k] for k in SPACE_KEYS}}))
    return out


def run(evaluate_many, voice, n, rng):
    rows = evaluate_many(space_points(voice, rng, n))
    for _ in range(3):
        best = sorted(ax.usable(rows), key=lambda r: sum(r["scores"][a] / pareto.STEP[a] for a in sc.AXES))[:20]
        rows += evaluate_many(refine(voice, best, rng, n // 3))
    uniq = {r["key"]: r for r in rows}
    return list(uniq.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dryfit", type=Path, required=True)
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--tag", default="stage2")
    a = ap.parse_args()
    seed = ax.dryfit_seeds(a.dryfit, 1)[0]
    voice = {k: seed[k] for k in seed if k not in pm.EXTRA}
    with ProcessPoolExecutor(a.workers) as ex:
        rows = run(lambda pts: list(ex.map(ax.evaluate, pts, chunksize=8)), voice, a.n, np.random.default_rng(1))
    (ax.OUT / f"{a.tag}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    fr = pareto.front(ax.usable(rows))
    (ax.OUT / f"{a.tag}.pareto.json").write_text(json.dumps(fr, indent=1))
    print(len(rows), "points, front", len(fr))
    for ax_name in sc.AXES:
        b = min(ax.usable(rows), key=lambda r: r["scores"][ax_name])
        print(ax_name, {k: round(v, 2) for k, v in b["scores"].items()})
    base = pareto.balanced(fr, pareto.STEP)
    print("balanced", {k: round(v, 2) for k, v in base["scores"].items()}, {k: base["params"][k] for k in SPACE_KEYS})


if __name__ == "__main__":
    main()
