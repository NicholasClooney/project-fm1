"""Spectral distance of each single-hit synth to the extracted first hit (mono, 22.05 kHz). One number set per
variant, reported on its own; never a success criterion (the metric is blind to the low end, ears decide).

    ../marinas-lab/venv/bin/python -m tools.m24.compare
"""
import json

import numpy as np

from tools.m23_1.blind import make_test3
from tools.m23_1.synth import metrics as M
from tools.m23_1.synth import models
from .analysis import source as S
from .synth import fit as F
from .synth import layers as L

PRE = int(0.004 * S.SR)
N = 2866


def window(sig, i_on):
    return sig[i_on - PRE:i_on - PRE + N]


def layered(names, n_total, i_on):
    """Sum of the named layers on a clock where index i_on is the click onset (sub starts before it)."""
    t = (np.arange(n_total) - i_on) / S.SR
    y = np.zeros(n_total)
    for k in names:
        p = L.load_params(k)
        if k == "sub":
            f = p["f1"] + (p["f0"] - p["f1"]) * np.exp(-np.maximum(t - p["t_on_ms"] * 1e-3, 0) / (p["glide_ms"] * 1e-3))
            ph = 2 * np.pi * np.cumsum(f) / S.SR + p["phase"]
            a = p["t_on_ms"] * 1e-3
            env = L.rise(t, a, p["rise_ms"] * 1e-3) * (1 - L.rise(t, a + (p["rise_ms"] + p["hold_ms"]) * 1e-3, p["fall_ms"] * 1e-3))
            y += 10 ** (p["db"] / 20) * env * np.sin(ph)
        else:
            y[i_on:] += L.render_layer(k, p, n_total - i_on, S.SR)
    return y


def main():
    seg, i_on, _ = F.reference()
    ref = window(seg, i_on)
    out = {}
    for label, names in (("click+body", ("click", "body")), ("click+noise+body", ("click", "noise", "body")),
                         ("click+noise+body+sub", ("click", "noise", "body", "sub"))):
        y = window(layered(names, len(seg), i_on), i_on)
        out[label] = {"stft_db": M.stft_db(y, ref), "band_db": [round(v, 1) for v in M.band_db(y, ref)]}
    pj = json.loads(make_test3.PARAMS.read_text())
    low, high = models.MODELS[pj["model"]].render(pj["params"], pj["seed"])
    on_h = int(round(0.0161 * S.SR))
    for label, h in (("hybrid-balanced high branch", high), ("hybrid-balanced with its sub", high + low)):
        y = np.pad(h, (0, N))[on_h - PRE:on_h - PRE + N]
        out[label] = {"stft_db": M.stft_db(y, ref), "band_db": [round(v, 1) for v in M.band_db(y, ref)]}
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
