"""Cluster fitted presets and rank shared instruments.

Params are bounded physical values; each is scaled by its bounds before k-means
so no parameter dominates. Ranking keeps every score dimension (no single
number): for each class, `coverage` = fraction of excerpts fitted, `worst` and
`median` per score key (lower is better for distance-like scores).
"""
from __future__ import annotations
import numpy as np
from sklearn.cluster import KMeans


def vectorize(presets: list[dict], bounds: dict[str, tuple[float, float]]):
    keys = sorted(bounds)
    X = np.array([[(p[k] - bounds[k][0]) / (bounds[k][1] - bounds[k][0] or 1) for k in keys] for p in presets])
    return keys, X


def cluster_presets(presets: list[dict], bounds: dict, k: int = 3, seed: int = 0) -> dict:
    """Return labels, cluster centres (in original units) and member counts."""
    keys, X = vectorize(presets, bounds)
    k = max(1, min(k, len(presets)))
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    centres = []
    for c in km.cluster_centers_:
        centres.append({kk: float(bounds[kk][0] + v * (bounds[kk][1] - bounds[kk][0])) for kk, v in zip(keys, c)})
    return {"labels": km.labels_.tolist(), "centres": centres,
            "sizes": np.bincount(km.labels_, minlength=k).tolist(), "inertia": float(km.inertia_)}


def rank_shared(results: list[dict]) -> list[dict]:
    """Rank class-level results by cross-excerpt generalisation, per score dimension."""
    rows = []
    for r in results:
        if r.get("status") != "done" or r["job"]["kind"] != "class":
            continue
        res = r["result"]
        per = res.get("per_excerpt_scores", [])
        fitted = [s for s in per if s]
        keys = sorted({k for s in fitted for k in s})
        rows.append({
            "class": r["job"]["target"], "seed": r["job"]["seed"], "job": r["job"]["id"],
            "coverage": len(fitted) / max(1, len(per)),
            "median": {k: float(np.median([s[k] for s in fitted if k in s])) for k in keys},
            "worst": {k: float(max(s[k] for s in fitted if k in s)) for k in keys},
            "seconds": r.get("seconds"), "evals": res.get("evals"),
        })
    return sorted(rows, key=lambda x: (x["class"], -x["coverage"]))
