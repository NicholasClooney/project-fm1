"""Render the opening of `sabgm_t0` (G, 9.7 s) with its 7 woodblock click notes replaced by layered synth hits.

    ../marinas-lab/venv/bin/python -m tools.m24.render [--out DIR] [--params DIR]

Same scaffolding as blind test 3 (`tools/m23_1/blind/make_test3.py`): G's own score and parameters, the 7 click
notes removed, the replacement added before G's single soft clip, one common lag, cut at 9.70 s with a 10 ms fade,
K-weighted loudness matched to the original clip. Outputs (git-ignored, `scratch/m24-out/renders/`):

    original.wav            the clip, as in blind test 3
    g.wav                   G
    ghybrid.wav             G with the existing hybrid-balanced click (no sub), identical to blind test 3
    m24-v1-click-body.wav   click + body
    m24-v2-click-body-sub.wav   + sub (pitch per hit as measured: 64 or 87 Hz; G's own bass also plays)
    m24-v3-full-stack.wav   click + noise + body + sub
    m24-v4-full-stack-accent.wav   the same with the measured per-hit gains (`params/accent.json`)

Level rule: one `base` scale puts the mean 300 Hz-highpassed rms (130 ms) of the full click+noise+body stack at
unit layer gains on that of the removed G knocks; every version uses it, times G's own velocity ratio per hit
(accent version: the measured gains instead, renormalised to the same mean power), so versions differ by what
they add, not by a level change. Layers are `synthesized`; `layers/` holds each one soloed (first hit) and the stack.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from tools.m23_1.blind import loudness
from tools.m23_1.blind import make_test3 as T3
from tools.m23_1.blind.make_test1 import CUT, FADE, PEAK, find_root, lag_samples, mono, shift_early, write16
from tools.marinas.events import Score
from tools.marinas.params import TimbreParams
from tools.marinas.render import SR, Renderer
from tools.marinas.marinas_score import BAR, START, marinas_score

from . import paths
from .synth import layers as L

HIT_N = int(0.16 * SR)


def load_layers(folder=None):
    return {n: L.load_params(n, folder) for n in L.LAYERS}


def hit_signals(layer_params, names, sr=SR, gains_db=None, sub_f_scale=1.0):
    p = {n: layer_params[n] for n in names}
    return L.render_hit(p, HIT_N, sr, gains_db, sub_f_scale)


def place(y, t_on, hit, onset_in_hit, sr=SR):
    i = int(round((t_on - onset_in_hit) * sr))
    y[i:i + len(hit)] += hit[:len(y) - i]


def hp_rms(x, win):
    return float(np.sqrt(np.mean(T3.hp300(x)[:win] ** 2)))


def synth_sets(layer_params, acc, ver, gain, f0_sub):
    """Hit signals (list, one per hit) for one version. `gain`: per hit scale. Returns list of arrays."""
    hits = []
    names = ver["layers"]
    for i, h in enumerate(acc["hits"]):
        gdb = dict(h["gain_db"]) if ver["accent"] else {}
        for k, v in ver["trim_db"].items():
            gdb[k] = gdb.get(k, 0.0) + v
        f_scale = h["sub_hz"] / f0_sub if "sub" in names else 1.0
        mix, _ = hit_signals(layer_params, names, SR, gdb, f_scale)
        hits.append(gain[i] * mix)
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(paths.out_root() / "renders"))
    ap.add_argument("--params", default=None, help="folder with click/noise/body/sub/accent json (default: synth/params)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    root = find_root()
    lab = root / "scratch/marinas-lab"
    lp = load_layers(a.params)
    acc = L.load_params("accent", a.params)
    versions = L.load_params("stack", a.params)["versions"]
    f0_sub = acc["first_hit_sub_hz"]
    # --- G and its 7 click notes (as blind test 3)
    sc = marinas_score()
    d = json.loads((lab / "baseline-G/marinas-G1.params.json").read_text())
    pr = TimbreParams(d["values"], d["gains"])
    seed = d["seed"]
    want = {round(START + j * BAR + i * 15 / 98 - 0.002, 5) for j in range(8) for i in T3.STEPS}
    click = sorted([n for n in sc.notes if n.instrument == "woodblock" and round(n.t0, 5) in want and n.t0 < CUT], key=lambda n: n.t0)
    assert len(click) == 7 == len(acc["hits"]), len(click)
    sc_wo = Score(tuple(n for n in sc.notes if n not in click), sc.length)
    r = Renderer()
    y_full = T3.pre_tanh(r.components(sc, pr, None, seed), pr)
    y_wo = T3.pre_tanh(r.components(sc_wo, pr, None, seed), pr)
    knocks = y_full - y_wo
    win = int(T3.HIT_S * SR)
    vel = np.array([n.vel for n in click])
    g_on = [T3.onset(knocks, n.t0 - 0.01, n.t0 + 0.05) for n in click]
    g_rms = np.array([float(np.sqrt(np.mean(T3.hp300(knocks)[int(t * SR) - 441: int(t * SR) - 441 + win] ** 2))) for t in g_on])
    # --- layers: onset reference and level base from the full click+noise+body stack at unit gain
    stack0, _ = hit_signals(lp, ("click", "noise", "body"))
    on0 = T3.onset(np.pad(stack0, (0, SR)), 0.0, 0.06)
    base = float(np.mean(g_rms)) / hp_rms(stack0, win)
    vgain = base * vel / vel.mean()
    sets = {}
    for name, ver in versions.items():
        if ver["accent"]:
            hits = synth_sets(lp, acc, ver, np.full(7, base), f0_sub)
            # renormalise: same mean hp300 power as the same stack without accent, so only the distribution changes
            flat = synth_sets(lp, acc, {**ver, "accent": False}, vgain, f0_sub)
            k = np.sqrt(np.mean([hp_rms(h, win) ** 2 for h in flat]) / np.mean([hp_rms(h, win) ** 2 for h in hits]))
            hits = [k * h for h in hits]
        else:
            hits = synth_sets(lp, acc, ver, vgain, f0_sub)
        y = y_wo.copy()
        for t, h in zip(g_on, hits):
            place(y, t, h, on0)
        sets[name] = {"y": y, "hit_hp300_rms": [hp_rms(h, win) for h in hits]}
    # --- existing hybrid reference (blind test 3 recipe: high branch only)
    pj = json.loads(T3.PARAMS.read_text())
    low, high = T3.models.MODELS[pj["model"]].render(pj["params"], pj["seed"])
    hy = resample_poly(high, SR // T3.models.SR, 1)
    hy_on = T3.onset(np.pad(hy, (0, SR)), 0.0, 0.06)
    hrms = hp_rms(hy, win)
    hbase = float(np.mean(g_rms)) / hrms
    y_h = y_wo.copy()
    for t, gn in zip(g_on, hbase * vel / vel.mean()):
        place(y_h, t, gn * hy, hy_on)
    # --- cut, align, match loudness (as blind test 3)
    ref, rate = mono(lab / "f-baseline/reference/clip.wav")
    assert rate == SR
    m = int(CUT * SR)
    raw = {"g": T3.G_SCALE * T3.soft_clip(y_full), "ghybrid": T3.G_SCALE * T3.soft_clip(y_h)}
    raw.update({k: T3.G_SCALE * T3.soft_clip(v["y"]) for k, v in sets.items()})
    lag_g = lag_samples(ref, raw["g"], rate, m)
    sig = {"original": ref[:m].copy()}
    sig.update({k: shift_early(v, lag_g)[:m] for k, v in raw.items()})
    fade = np.ones(m)
    nf = int(FADE * rate)
    fade[-nf:] = np.linspace(1, 0, nf)
    sig = {k: v * fade for k, v in sig.items()}
    lufs0 = {k: loudness.lufs(v[:, None], rate) for k, v in sig.items()}
    gn = {k: 10 ** ((lufs0["original"] - lufs0[k]) / 20) for k in sig}
    common = min(1.0, PEAK / max(np.abs(sig[k]).max() * gn[k] for k in sig))
    for k, v in sig.items():
        write16(out / f"{k}.wav", v * gn[k], rate, common)
    # --- soloed layers and the stack for one hit (first hit params, 22.05 kHz is the source; rendered at 44.1 kHz)
    ldir = out.parent / "layers"
    ldir.mkdir(exist_ok=True)
    mix, parts = hit_signals(lp, L.LAYERS)
    ref_rms = max(np.abs(mix).max(), 1e-9)
    for k, v in list(parts.items()) + [("stack", mix)]:
        write16(ldir / f"layer-{k}_synthesized.wav", np.pad(v, (0, SR // 2)), SR, 0.9 / ref_rms)
    report = {"cut_s": CUT, "lag_samples_g": lag_g, "click_note_times_s": [n.t0 for n in click], "g_knock_onset_s": g_on,
              "layer_onset_in_hit_s": on0, "hybrid_onset_in_hit_s": hy_on, "base": base,
              "g_knock_hp300_rms": g_rms.tolist(),
              "hit_hp300_rms": {k: v["hit_hp300_rms"] for k, v in sets.items()},
              "lufs_before": lufs0, "gain_to_match_db": {k: float(20 * np.log10(v)) for k, v in gn.items()},
              "common_scale_db": float(20 * np.log10(common)),
              "lufs_after": {k: loudness.lufs(loudness.read_wav(out / f"{k}.wav")[0], rate) for k in sig},
              "crest_db": {k: float(20 * np.log10(np.abs(v).max() / np.sqrt(np.mean(v * v)))) for k, v in sig.items()},
              "rms_diff_db_rel_g": {}}
    gref = sig["g"] * gn["g"]
    for k in sig:
        if k in ("g", "original"):
            continue
        dd = sig[k] * gn[k] - gref
        report["rms_diff_db_rel_g"][k] = float(20 * np.log10(np.sqrt(np.mean(dd ** 2)) / np.sqrt(np.mean(gref ** 2))))
    (out / "build-report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: report[k] for k in ("base", "lufs_after", "crest_db", "rms_diff_db_rel_g")}, indent=1))


if __name__ == "__main__":
    main()
