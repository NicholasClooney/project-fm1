"""Spearman of each distance-to-original metric against the user's ratings, pooled and per round.

    scratch/tools/embed-venv/bin/python -m embed.benchmark [--rounds scratch/embed/rounds.json] [--out scratch/embed/benchmark.json]

Needs the vectors from embed.extract for the clap and mert rows (skipped when absent). A good metric has a strongly
negative rho: the farther from the original, the lower the rating.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from embed import metrics
from embed.audio import load_mono
from embed.extract import vector_path
from embed.items import load_items

MERT_LAYERS = range(13)


def spearman(x, y):
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return float("nan")
    return float(spearmanr(x, y)[0])


def distances(items):
    """{metric: [distance per item]}."""
    audio = {}
    load = lambda p: audio.setdefault(p, load_mono(p, metrics.SR))
    out = {name: [fn(load(it.wav), load(it.original)) for it in items] for name, fn in metrics.SIGNAL_METRICS.items()}
    vec = lambda model, p: np.load(vector_path(model, p)) if vector_path(model, p).exists() else None
    if all(vec("clap", it.wav) is not None and vec("clap", it.original) is not None for it in items):
        out["clap"] = [metrics.cosine_distance(vec("clap", it.wav), vec("clap", it.original)) for it in items]
    if all(vec("mert", it.wav) is not None and vec("mert", it.original) is not None for it in items):
        cache = {}
        get = lambda p: cache.setdefault(p, np.load(vector_path("mert", p)).astype(np.float32))
        for k in MERT_LAYERS:
            out[f"mert_mean_L{k}"] = [metrics.cosine_distance(get(it.wav)[k].mean(0), get(it.original)[k].mean(0)) for it in items]
            out[f"mert_frame_L{k}"] = [metrics.frame_cosine_distance(get(it.wav)[k], get(it.original)[k]) for it in items]
        out["mert_mean_all"] = [float(np.mean([out[f"mert_mean_L{k}"][i] for k in MERT_LAYERS])) for i in range(len(items))]
        out["mert_frame_all"] = [float(np.mean([out[f"mert_frame_L{k}"][i] for k in MERT_LAYERS])) for i in range(len(items))]
    return out


def evaluate(items, dist, n_boot=2000, seed=0):
    """Rows: pooled rho with a bootstrap 95% interval over items, per-round rho, and the mean of the informative rounds."""
    y = np.array([it.rating for it in items])
    rounds = np.array([it.round for it in items])
    rng = np.random.default_rng(seed)
    rows = {}
    for name, d in dist.items():
        d = np.array(d)
        boots = []
        for _ in range(n_boot):
            idx = rng.integers(0, len(y), len(y))
            r = spearman(d[idx], y[idx])
            if not np.isnan(r):
                boots.append(r)
        per_round = {int(r): spearman(d[rounds == r], y[rounds == r]) for r in sorted(set(rounds))}
        informative = [v for r, v in per_round.items() if (rounds == r).sum() >= 8 and not np.isnan(v)]
        rows[name] = {
            "pooled": spearman(d, y),
            "ci": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
            "per_round": per_round,
            "mean_round": float(np.mean(informative)) if informative else float("nan"),
        }
    return rows


def leave_round_out(items, dist, family, min_n=8):
    """Honest layer choice: for each round with at least min_n items, pick the member of `family` (metric names) with the
    best pooled rho on the other rounds, and report its rho on the held-out round. Returns {round: (name, rho)}."""
    y = np.array([it.rating for it in items])
    rounds = np.array([it.round for it in items])
    out = {}
    for r in sorted(set(rounds)):
        held = rounds == r
        if held.sum() < min_n or np.ptp(y[held]) == 0:
            continue
        pick = min(family, key=lambda n: spearman(np.array(dist[n])[~held], y[~held]))
        out[int(r)] = (pick, spearman(np.array(dist[pick])[held], y[held]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", default="scratch/embed/rounds.json")
    ap.add_argument("--out", default="scratch/embed/benchmark.json")
    a = ap.parse_args(argv)
    items = load_items(a.rounds)
    dist = distances(items)
    rows = evaluate(items, dist)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"n": len(items), "rows": rows, "distances": dist, "items": [[it.round, it.id, it.rating] for it in items]}, indent=1))
    print(f"n={len(items)} rated candidates; rho = Spearman(distance, rating), negative is good")
    for name, r in sorted(rows.items(), key=lambda kv: kv[1]["pooled"]):
        pr = " ".join(f"r{k}:{v:+.2f}" for k, v in r["per_round"].items())
        print(f"{name:16s} pooled {r['pooled']:+.2f} [{r['ci'][0]:+.2f},{r['ci'][1]:+.2f}] mean-round {r['mean_round']:+.2f}  {pr}")

    for label, fam in (("mert_mean", [f"mert_mean_L{k}" for k in MERT_LAYERS]), ("mert_frame", [f"mert_frame_L{k}" for k in MERT_LAYERS])):
        if fam[0] in dist:
            res = leave_round_out(items, dist, fam)
            print(f"leave-one-round-out layer pick, {label}: " + " ".join(f"r{r}:{n.split('_')[-1]}={v:+.2f}" for r, (n, v) in res.items()) + f"  mean {np.mean([v for _, v in res.values()]):+.2f}")


if __name__ == "__main__":
    main()
