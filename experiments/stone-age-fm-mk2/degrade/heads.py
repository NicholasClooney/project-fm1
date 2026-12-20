"""Per-axis distance heads: one ridge model per damage axis that maps the clip-vs-reference features
to a severity in [0, 1] for that axis (0 for a clean clip or a clip damaged on another axis).

    uv run python -m degrade.heads train [--features scratch/degrade/features.jsonl]
    uv run python -m degrade.heads report            # held-out numbers, writes scratch/degrade/report.json

Held-out checks: unseen seeds on both sources, and train on one source then test on the other.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from . import dataset, features
from .spec import AXIS_NAMES

OUT = dataset.OUT
ALPHAS = (0.1, 1.0, 10.0, 100.0)


Z_CLIP = 8.0  # a feature that never moved in training (a mono source has no stereo spread) must not blow up


def expand(Z):
    """Signed and unsigned: the heads need |shift| for axes whose direction is random (level, timing)."""
    Z = np.clip(Z, -Z_CLIP, Z_CLIP)
    return np.hstack([Z, np.abs(Z)])


def matrix(rows):
    X = np.array([features.vector(r["f"]) for r in rows])
    return X


def targets(rows, axis):
    return np.array([r["severity"] if r["axis"] == axis else 0.0 for r in rows])


def fit_ridge(X, y, alpha):
    mu, sd = X.mean(0), np.maximum(X.std(0), 1e-3)
    E = expand((X - mu) / sd)
    ym = y.mean()
    w = np.linalg.solve(E.T @ E + alpha * np.eye(E.shape[1]), E.T @ (y - ym))
    return {"mu": mu, "sd": sd, "w": w, "bias": float(ym), "alpha": alpha}


def predict(m, X):
    return expand((np.atleast_2d(X) - m["mu"]) / m["sd"]) @ m["w"] + m["bias"]


def pick_alpha(X, y, groups):
    """Alpha with the lowest error on a held-out third (by group, so a seed is never in both)."""
    ids = np.unique(groups)
    held = np.isin(groups, ids[::3])
    best = min(ALPHAS, key=lambda a: np.mean((predict(fit_ridge(X[~held], y[~held], a), X[held]) - y[held]) ** 2))
    return best


def train(rows):
    X = matrix(rows)
    groups = np.array([r["seed"] for r in rows])
    heads = {}
    for axis in AXIS_NAMES:
        y = targets(rows, axis)
        heads[axis] = fit_ridge(X, y, pick_alpha(X, y, groups))
    return heads


def auc(pos, neg):
    """Probability that a random positive scores above a random negative (ties half)."""
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    allv = np.concatenate([pos, neg])
    ranks = allv.argsort().argsort() + 1.0
    for v in np.unique(allv):
        ranks[allv == v] = ranks[allv == v].mean()
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def evaluate(heads, rows):
    """Per head: Spearman with severity over own-axis clips, AUC own-axis vs the rest, MAE of the
    prediction. Plus the axis picked by the largest prediction for every damaged clip."""
    X = matrix(rows)
    P = np.array([predict(heads[a], X) for a in AXIS_NAMES]).T  # clips x axes
    axes = np.array([r["axis"] for r in rows])
    sev = np.array([r["severity"] for r in rows])
    out = {"heads": {}, "n": len(rows)}
    for j, a in enumerate(AXIS_NAMES):
        own = axes == a
        if not own.any():  # e.g. width on a mono source
            out["heads"][a] = {"spearman_own": float("nan"), "auc_vs_rest": float("nan"), "mae": float("nan")}
            continue
        out["heads"][a] = {
            "spearman_own": float(spearmanr(P[own, j], sev[own])[0]),
            "auc_vs_rest": auc(P[own, j], P[~own, j]),
            "mae": float(np.abs(P[:, j] - targets(rows, a)).mean()),
        }
    damaged = axes != "clean"
    pick = np.array(AXIS_NAMES)[P[damaged].argmax(axis=1)]
    out["axis_accuracy"] = float((pick == axes[damaged]).mean())
    out["confusion"] = {a: {b: int(((axes[damaged] == a) & (pick == b)).sum()) for b in AXIS_NAMES} for a in AXIS_NAMES}
    return out


def splits(rows, seed_cut=70):
    """name -> (train rows, test rows)."""
    out = {"unseen_seeds": ([r for r in rows if r["seed"] < seed_cut], [r for r in rows if r["seed"] >= seed_cut])}
    for a, b in (("original", "synthetic"), ("synthetic", "original")):
        out[f"train_{a}_test_{b}"] = ([r for r in rows if r["source"] == a], [r for r in rows if r["source"] == b])
    return out


def save(heads, path):
    Path(path).write_text(json.dumps({"names": features.NAMES, "axes": AXIS_NAMES, "heads": {
        a: {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in m.items()} for a, m in heads.items()}}))


def load(path):
    d = json.loads(Path(path).read_text())
    assert d["names"] == features.NAMES, "feature list changed, retrain"
    return {a: {k: (np.array(v) if isinstance(v, list) else v) for k, v in m.items()} for a, m in d["heads"].items()}


def score(heads, f):
    """Severity per axis for one feature dict (features.compute output)."""
    x = features.vector(f)
    return {a: float(predict(heads[a], x)[0]) for a in AXIS_NAMES}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cmd", choices=("train", "report"))
    p.add_argument("--features", default=str(OUT / "features.jsonl"))
    a = p.parse_args(argv)
    rows = dataset.load_rows(a.features)
    if a.cmd == "train":
        save(train(rows), OUT / "heads.json")
        print(f"trained on {len(rows)} clips -> {OUT / 'heads.json'}")
        return
    report = {name: evaluate(train(tr), te) for name, (tr, te) in splits(rows).items()}
    (OUT / "report.json").write_text(json.dumps(report, indent=1))
    for name, r in report.items():
        print(f"\n{name}  (test clips {r['n']}, axis accuracy {r['axis_accuracy']:.3f})")
        for ax, m in r["heads"].items():
            print(f"  {ax:12s} spearman {m['spearman_own']:.3f}  auc {m['auc_vs_rest']:.3f}  mae {m['mae']:.3f}")


if __name__ == "__main__":
    main()
