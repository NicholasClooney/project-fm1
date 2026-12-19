"""Fit one model version to the reference hit with differential evolution.

    scratch/marinas-lab/venv/bin/python tools/m23-1/synth/fit.py MODEL VERSION [--iters N]

Writes tools/m23-1/synth/params/MODEL-VERSION.json (parameters only, no audio). Versions differ in
loss weighting and noise seed, so they sound different on purpose; see VERSIONS.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import differential_evolution

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics  # noqa: E402
import models  # noqa: E402
import refmod  # noqa: E402

#            band weights:  0-130 130-300 300-700 700-1.5k 1.5-3k 3-6k 6-11k
VERSIONS = {
    "balanced": dict(stft=1.0, early=0.5, cent=1.0, band_w=[1, 1, 1, 1, 1, 1, 1], seed=1),
    "punch": dict(stft=0.7, early=3.0, cent=1.0, band_w=[0.7, 0.7, 1, 1.5, 2, 2, 2], seed=2),
    "thump": dict(stft=0.7, early=0.5, cent=0.4, band_w=[4, 3, 1, 0.6, 0.4, 0.3, 0.3], seed=3),
    "airy": dict(stft=0.7, early=1.0, cent=3.0, band_w=[0.6, 0.6, 1, 1.5, 3, 4, 4], seed=4),
}


def make_ref():
    r, x = refmod.load_ref()
    return refmod.mono(x)


def render_mono(model, p, seed):
    low, high = model.render(p, seed)
    return low + high


def vec_to_p(model, v):
    return {s[0]: float(x) for s, x in zip(model.specs, v)}


def fit(name, version, iters):
    model = models.MODELS[name]
    w = VERSIONS[version]
    ref = make_ref()
    bounds = [(s[1], s[2]) for s in model.specs]
    x0 = np.array([s[3] for s in model.specs], float)

    def loss(v):
        y = render_mono(model, vec_to_p(model, v), w["seed"])
        if not np.all(np.isfinite(y)):
            return 1e3
        return metrics.fit_loss(y, ref, w)

    res = differential_evolution(loss, bounds, x0=x0, maxiter=iters, popsize=8, tol=1e-6, seed=w["seed"],
                                 polish=False, init="sobol", mutation=(0.4, 0.9), recombination=0.8)
    p = vec_to_p(model, res.x)
    out = Path(__file__).resolve().parent / "params"
    out.mkdir(exist_ok=True)
    (out / f"{name}-{version}.json").write_text(json.dumps({"model": name, "version": version, "seed": w["seed"],
                                                           "loss": res.fun, "params": p}, indent=1))
    print(name, version, "loss", round(res.fun, 3), "x0 loss", round(loss(x0), 3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("version")
    ap.add_argument("--iters", type=int, default=150)
    a = ap.parse_args()
    fit(a.model, a.version, a.iters)
