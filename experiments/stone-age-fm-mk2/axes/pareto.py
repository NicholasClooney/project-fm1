"""Pareto bookkeeping over the four axes (all minimised) and the pick of one-axis-step candidates."""
import numpy as np

from .scores import AXES

# grid for epsilon dominance: points in the same cell count as one, which keeps the set small
EPS = {"notes": 0.01, "timbre": 0.1, "space": 0.05, "level": 0.1}
# the smallest difference on one axis that is a clear step (assumed audible; see per-axis-scores.md)
STEP = {"notes": 0.15, "timbre": 2.0, "space": 0.6, "level": 3.0}


def vec(row):
    return np.array([row["scores"][a] for a in AXES])


def cell(row):
    return tuple(int(np.floor(row["scores"][a] / EPS[a])) for a in AXES)


def dominates(a, b):
    return all(x <= y for x, y in zip(a, b)) and a != b


def front(rows):
    """Non-dominated rows by epsilon cell (one row per cell: the one with the lowest summed rank)."""
    best = {}
    for r in rows:
        if any(np.isnan(r["scores"][a]) for a in AXES):
            continue
        c = cell(r)
        if c not in best or sum(r["scores"].values()) < sum(best[c]["scores"].values()):
            best[c] = r
    cells = list(best)
    arr = np.array(cells)
    keep = []
    for i, c in enumerate(cells):
        d = np.all(arr <= arr[i], axis=1) & np.any(arr < arr[i], axis=1)
        if not d.any():
            keep.append(best[c])
    return keep


def axis_best(rows, n=12):
    return {a: sorted((r for r in rows if not np.isnan(r["scores"][a])), key=lambda r: r["scores"][a])[:n] for a in AXES}


def balanced(rows, scale):
    """The row with the lowest sum of axis scores, each divided by its scale."""
    return min(rows, key=lambda r: sum(r["scores"][a] / scale[a] for a in AXES))


def pick_steps(base, pool, step=STEP, tol=0.25):
    """For each axis the pool row that differs from base by at least step[axis] on that axis (the smallest such
    difference, in the better direction first) while every other axis stays within tol * step of the base.
    Returns {axis: row or None}."""
    out = {}
    for a in AXES:
        ok = []
        for r in pool:
            d = r["scores"][a] - base["scores"][a]
            others = all(abs(r["scores"][o] - base["scores"][o]) <= tol * step[o] for o in AXES if o != a)
            if others and abs(d) >= step[a]:
                ok.append((d, r))
        # prefer the better (negative) side, then the smallest step
        ok.sort(key=lambda x: (x[0] > 0, abs(x[0])))
        out[a] = ok[0][1] if ok else None
    return out
