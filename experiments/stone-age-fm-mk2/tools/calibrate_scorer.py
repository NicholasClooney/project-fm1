"""Fit scorer weights to the pairwise answers (Bradley-Terry, few parameters) and compare with the current scorer.

Usage (from experiments/stone-age-fm-mk2/):
    uv run python tools/calibrate_scorer.py features   # per-axis scores of the pool clips -> scratch/calibrate/axes.json
    HF_HUB_OFFLINE=1 scratch/tools/embed-venv/bin/python -m embed.pairwise_vectors   # -> scratch/calibrate/embed.json
    uv run python tools/calibrate_scorer.py fit        # leave-one-out agreement, weights -> scratch/calibrate/fit.json

Each clip has features (lower = closer to the original): the four axis scores, MERT L8 frame distance, CLAP distance.
An answer "a beats b" has probability sigmoid(-w . (f(a) - f(b))); "same" counts as half a win each way. Features are
divided by their spread over the pool; ridge penalty keeps the weights small. The current scorer is the Pareto step
sum, sum(axis / STEP[axis]), as a fixed weight vector (no fitting). Agreement = share of decisive answers predicted.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

CAL = Path("scratch/calibrate")
POOL = Path("scratch/pairwise")
AXES = ("notes", "timbre", "space", "level")
STEP = {"notes": 0.15, "timbre": 2.0, "space": 0.6, "level": 3.0}  # axes.pareto.STEP
RIDGE = 0.1


def sources(cid):
    """Full-length wav behind a pool clip."""
    if cid.startswith("axis-"):
        return Path("scratch/axes/candidates2") / f"{cid[5:]}.wav"
    if cid.startswith("round"):
        rnd, name = cid.split("-", 1)
        return Path("scratch/rounds") / rnd / "candidates" / f"{name}.wav"
    if cid == "anchor-clean":
        return Path("scratch/degrade/audio/original-clean-s0.wav")
    return Path("scratch/degrade/audio") / f"original-{cid[7:-3]}-L{cid[-1]}-s0.wav"


def axis_features():
    from axes import search as se
    from axes import scores as sc
    from axes import stereo
    from scipy.io import wavfile
    _, target, _ = se.load_context()
    out = {}
    for cid in json.loads((POOL / "manifest.json").read_text())["clips"]:
        cid = cid["id"]
        sr, x = wavfile.read(sources(cid))
        s, _ = sc.score_all(target, stereo.resample_lr(x, sr))
        out[cid] = {k: float(v) for k, v in s.items()}
        print(cid, out[cid], flush=True)
    CAL.joinpath("axes.json").write_text(json.dumps(out, indent=1))


NAMES = AXES + ("mert8", "clap")


def load_features():
    ax = json.loads((CAL / "axes.json").read_text())
    em = json.loads((CAL / "embed.json").read_text())
    ids = sorted(ax)
    f = np.array([[ax[i][a] for a in AXES] + [em[i]["mert_L8"], em[i]["clap"]] for i in ids])
    return ids, f


def pairs(ids, results):
    """(index a, index b, p_a_wins) per answer; same = 0.5."""
    ix = {c: i for i, c in enumerate(ids)}
    return [(ix[r["a"]], ix[r["b"]], {"a": 1.0, "b": 0.0, "same": 0.5}[r["choice"]]) for r in results["answers"]]


def fit(d, p, ridge=RIDGE):
    """d: (n, k) feature differences a-b (scaled), p: share of a winning. Non-negative weights (lower is closer)."""
    k = d.shape[1]

    def nll(w):
        z = -d @ w
        return np.sum(np.logaddexp(0, -z) * p + np.logaddexp(0, z) * (1 - p)) + ridge * w @ w
    return minimize(nll, np.ones(k) * 0.1, bounds=[(0, None)] * k).x


def agree(w, d, p):
    """Share of decisive answers where the weights put the winner lower."""
    m = p != 0.5
    return float(np.mean((-d[m] @ w > 0) == (p[m] > 0.5))), int(m.sum())


def main(argv):
    if argv[0] == "features":
        return axis_features()
    ids, f = load_features()
    results = json.loads((POOL / "results.json").read_text())
    prs = pairs(ids, results)
    scale = f.std(0)
    fs = f / scale
    d = np.array([fs[a] - fs[b] for a, b, _ in prs])
    p = np.array([q for *_, q in prs])
    cur = np.array([1 / STEP[a] for a in AXES] + [0, 0]) * scale  # current scorer in scaled units
    sets = {"axes4": [0, 1, 2, 3], "mert8": [4], "clap": [5], "axes4+mert8": [0, 1, 2, 3, 4], "axes4+mert8+clap": list(range(6)),
            "mert8+clap": [4, 5]}
    rep = {"n_answers": len(prs), "n_decisive": int((p != 0.5).sum()), "current": agree(cur, d, p)[0], "sets": {}}
    for name, cols in sets.items():
        hits = []
        for i in range(len(prs)):
            if p[i] == 0.5:
                continue
            tr = np.arange(len(prs)) != i
            w = fit(d[tr][:, cols], p[tr])
            hits.append(float(-d[i, cols] @ w > 0) == float(p[i] > 0.5))
        w = fit(d[:, cols], p)
        rep["sets"][name] = {"loo": float(np.mean(hits)), "train": agree(w, d[:, cols], p)[0],
                             "weights_per_raw_unit": {NAMES[c]: float(x / scale[c]) for c, x in zip(cols, w)}}
    # the all-answers ridge-fit weights for the best set go to the search
    best = max(rep["sets"], key=lambda n: rep["sets"][n]["loo"])
    rep["best"] = best
    CAL.joinpath("fit.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:] or ["fit"])
