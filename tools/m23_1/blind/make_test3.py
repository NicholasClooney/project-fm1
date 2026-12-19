"""Build blind test 3 (original vs G vs G with the hybrid-balanced synth click) under scratch/m23-1-out/blind-3/.

    PYTHONPATH=. scratch/marinas-lab/venv/bin/python tools/m23_1/blind/make_test3.py [--out DIR]

Run from the repo root or a worktree under scratch/ (inputs are found in the main checkout).

How G makes the opening click. G is `tools/marinas` rendering the Marinas score with the parameters in
`baseline-G/marinas-G1.params.json` (seed 98); `marinas-G.wav` is exactly that render scaled by 1.26619
(checked here, residual 0). The click replays of the original (above 300 Hz, template match against the
extracted first hit) fall at clip times 1.751, 2.360, 4.201, 4.808, 6.650, 7.257 and 9.100 s, which are
G's `woodblock` notes at bar steps 7 and 11 of each bar (the 588 Hz knocks, velocity .079 and .083, at
step time minus 2 ms: 1.764, 2.376, 4.213, 4.825, 6.662, 7.274, 9.111 s). G's `drum` notes (the skin
drum, steps 1, 2, 4.65 ... ) do not sit on the click replays, and G's other woodblock knocks are other
steps, so only those 7 knock notes are the click.

Replacement. Those 7 notes are removed from G's score (the other notes, bass, drums, other knocks, tone,
are untouched and render from the same params and seed), and the hybrid-balanced model (`synth/params`,
rendered by `synth/models.py` only, no source samples or residuals) is added at the same event times in the
summed signal before G's own single tanh soft clip. Only the model's `high` branch (the click: struck modes,
noise, body, panned right in the stereo model, mono here) is used: the 62 Hz sub branch is dropped, because
G's bass already plays at every one of these hits (bass notes at the same steps) and the sub would double it.
Placement: the synth click onset (first time the 300 Hz-highpassed envelope reaches 25 % of its peak) is put
on the measured onset of the removed G knock at each event. Gain: one common scale sets the mean 300 Hz
highpassed rms over 130 ms equal to that of the removed G knocks, and each hit is then scaled by G's own
velocity (note.vel / mean vel, i.e. .079 and .083); the measured replay gains of the original (the second
click of each pair about 6 dB lower) are NOT used.

Candidates: g and ghybrid only. Reference: the original clip, as in test 1. All cut at 9.70 s, 10 ms fade,
aligned to the original by one lag (the onset-envelope lag of G, whole samples), then K-weighted loudness
matched to the original, one common scale. Slot to id mapping is only in the results file the server writes.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfilt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))   # worktree / repo root, for tools.marinas
import loudness  # noqa: E402
from make_test1 import CUT, FADE, PEAK, find_root, lag_samples, mono, shift_early, write16  # noqa: E402

from tools.marinas.marinas_score import BAR, START, marinas_score  # noqa: E402
from tools.marinas.params import TimbreParams  # noqa: E402
from tools.marinas.registry import REGISTRY  # noqa: E402
from tools.marinas.render import SR, Renderer  # noqa: E402
from tools.marinas.events import Score  # noqa: E402
from tools.m23_1.synth import models  # noqa: E402

STEPS = (7, 11)          # bar steps (sixteenths) of the click replays
HIT_S = 0.13
G_SCALE = 1.26619        # marinas-G.wav = this render times this (checked)
PARAMS = HERE.parent / "synth/params/hybrid-balanced.json"


def pre_tanh(parts, params):
    """Sum of the components exactly as Renderer.mix does, before the soft clip."""
    y = 0
    for inst in REGISTRY.instruments.values():
        for comp in inst.components:
            a, b = parts[comp.name]
            if comp.tail_tau:
                y = y + a * params.gains.get(comp.name + "_attack", 1.0) + b * params.gains.get(comp.name + "_tail", 1.0)
            else:
                y = y + a * inst.fixed_gain * params.gains.get(comp.name, 1.0)
    return y


def soft_clip(y):
    return 21855 / 32768 * np.tanh(1.65 * y)


def hp300(x):
    return sosfilt(butter(4, 300 / (SR / 2), "high", output="sos"), x)


def onset(x, t_lo, t_hi):
    """First time in [t_lo, t_hi] where the 1 ms smoothed |highpassed x| reaches 25 % of its peak there."""
    i, j = int(t_lo * SR), int(t_hi * SR)
    e = np.convolve(np.abs(hp300(x))[i:j], np.ones(44) / 44, "same")
    return (i + int(np.argmax(e >= 0.25 * e.max()))) / SR


def main():
    root = find_root()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(root / "scratch/m23-1-out/blind-3"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    lab = root / "scratch/marinas-lab"
    sc = marinas_score()
    d = json.loads((lab / "baseline-G/marinas-G1.params.json").read_text())
    pr = TimbreParams(d["values"], d["gains"])
    seed = d["seed"]
    # the click notes: woodblock knocks at steps 7 and 11, at step time - 2 ms
    want = {round(START + j * BAR + i * 15 / 98 - 0.002, 5) for j in range(8) for i in STEPS}
    click = [n for n in sc.notes if n.instrument == "woodblock" and round(n.t0, 5) in want and n.t0 < CUT]
    click.sort(key=lambda n: n.t0)
    assert len(click) == 7, len(click)
    sc_wo = Score(tuple(n for n in sc.notes if n not in click), sc.length)
    r = Renderer()
    n_all = round(sc.length * SR)
    y_full = pre_tanh(r.components(sc, pr, None, seed), pr)
    y_wo = pre_tanh(r.components(sc_wo, pr, None, seed), pr)
    g_ref, _ = loudness.read_wav(lab / "baseline-G/marinas-G.wav")
    m = int(CUT * SR)
    resid = float(np.abs(g_ref.mean(axis=1)[:m] - G_SCALE * soft_clip(y_full)[:m]).max())
    assert resid < 1e-3, resid
    knocks = y_full - y_wo                                  # the removed G click notes, pre clip
    # hybrid click: high branch only (no 62 Hz sub), 22.05 kHz -> 44.1 kHz
    pj = json.loads(PARAMS.read_text())
    low, high = models.MODELS[pj["model"]].render(pj["params"], pj["seed"])
    hy = resample_poly(high, SR // models.SR, 1)
    hy_on = onset(np.pad(hy, (0, SR)), 0.0, 0.06)
    vel = np.array([n.vel for n in click])
    win = int(HIT_S * SR)
    g_on = [onset(knocks, n.t0 - 0.01, n.t0 + 0.05) for n in click]
    g_rms = [float(np.sqrt(np.mean(hp300(knocks)[int(t * SR) - 441: int(t * SR) - 441 + win] ** 2))) for t in g_on]
    hy_rms = float(np.sqrt(np.mean(hp300(hy)[:win] ** 2)))
    base = float(np.mean(g_rms)) / hy_rms
    gains = base * vel / vel.mean()
    y_new = y_wo.copy()
    for t, gn in zip(g_on, gains):
        i = int(round((t - hy_on) * SR))
        y_new[i:i + len(hy)] += gn * hy
    new_rms = [float(np.sqrt(np.mean(hp300(gn * hy)[:win] ** 2))) for gn in gains]
    # measure the result against the original clip
    ref, rate = mono(lab / "f-baseline/reference/clip.wav")
    assert rate == SR
    sig = {"original": ref[:m].copy()}
    raw = {"g": G_SCALE * soft_clip(y_full), "ghybrid": G_SCALE * soft_clip(y_new)}
    lag_g = lag_samples(ref, raw["g"], rate, m)
    report = {"cut_s": CUT, "fade_s": FADE, "rate": rate, "g_render_vs_marinas_G_wav_max_abs_diff": resid,
              "click_note_times_s": [n.t0 for n in click], "click_note_vel": vel.tolist(),
              "g_knock_onset_s": g_on, "hybrid_click_onset_in_hit_s": hy_on,
              "hybrid_hit_start_s": [t - hy_on for t in g_on],
              "g_knock_hp300_rms": g_rms, "hybrid_hp300_rms_unit": hy_rms, "hybrid_hit_gains": gains.tolist(),
              "hybrid_hp300_rms_after_gain": new_rms, "sub_branch_used": False,
              "lag_samples": {"g": lag_g, "ghybrid_own": lag_samples(ref, raw["ghybrid"], rate, m)}}
    for k, v in raw.items():
        sig[k] = shift_early(v, lag_g)[:m]       # one common lag, so G and G+hybrid stay sample aligned
    fade = np.ones(m)
    nf = int(FADE * rate)
    fade[-nf:] = np.linspace(1, 0, nf)
    sig = {k: v * fade for k, v in sig.items()}
    lufs0 = {k: loudness.lufs(v[:, None], rate) for k, v in sig.items()}
    target = lufs0["original"]
    gn_ = {k: 10 ** ((target - lufs0[k]) / 20) for k in sig}
    peak = max(np.abs(sig[k]).max() * gn_[k] for k in sig)
    common = min(1.0, PEAK / peak)
    report["lufs_before"] = lufs0
    report["gain_to_match_db"] = {k: 20 * np.log10(g_) for k, g_ in gn_.items()}
    report["common_scale_db"] = 20 * np.log10(common)
    for k, v in sig.items():
        write16(out / f"{k}.wav", v * gn_[k], rate, common)
    report["lufs_after"] = {k: loudness.lufs(loudness.read_wav(out / f"{k}.wav")[0], rate) for k in sig}
    report["crest_db"] = {k: 20 * np.log10(np.abs(v).max() / np.sqrt(np.mean(v * v))) for k, v in sig.items()}
    diff = sig["ghybrid"] * gn_["ghybrid"] - sig["g"] * gn_["g"]
    report["ghybrid_minus_g_rms_db_rel_g"] = float(20 * np.log10(np.sqrt(np.mean(diff ** 2)) / np.sqrt(np.mean((sig["g"] * gn_["g"]) ** 2))))
    manifest = {"reference": {"file": "original.wav"},
                "candidates": [{"id": "g", "file": "g.wav"}, {"id": "ghybrid", "file": "ghybrid.wav"}],
                "loop": {"start": 0.0, "end": CUT},
                "loops": [{"start": 0.0, "end": CUT}, {"start": 1.6, "end": 2.6}, {"start": 0.0, "end": 4.0},
                          {"start": 4.0, "end": 8.0}]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out / "build-report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
