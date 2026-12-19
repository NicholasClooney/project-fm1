"""G ablations for Marinas. Resumable: finished configs are skipped, evaluations are logged.

  python -m tools.marinas.g_run --ref ../../scratch/marinas-lab/f-baseline/reference/clip.wav \
      --f-wav ../../scratch/marinas-lab/f-baseline/examples/Marinas-F.wav --out ../../scratch/marinas-lab/g

Protocol (same for F and G): seed 98; fit on bars 0-1 only; held-out: bar 2 (F's own test bar) and
bars 3-7 (never fitted, includes the flute). Selection uses train loss only."""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from .fit import InnerFit, outer_search, fmetric, seg_samples, load_ref, gain_boundary_hits
from .marinas_score import marinas_score
from .params import TimbreParams
from .registry import REGISTRY
from .render import Renderer, SR
from . import score as scoremod

SEGS = {"train_b01": (0, 2), "heldout_b2": (2, 1), "heldout_b3_7": (3, 5)}


def lf_gap_db(ref, syn, lo=30, hi=150):
    """Mean over frames of |dB difference| of energy in the low band (the 'low-frequency gap')."""
    n = 4096
    f = np.fft.rfftfreq(n, 1 / SR); m = (f >= lo) & (f <= hi)
    def e(x):
        a = np.lib.stride_tricks.sliding_window_view(x, n)[::n // 2]
        return 10 * np.log10((abs(np.fft.rfft(a * np.hanning(n), axis=1))[:, m] ** 2).sum(1) + 1e-12)
    return float(np.mean(np.abs(e(ref) - e(syn))))


def evaluate(ref, y):
    out = {}
    for k, (a, b) in SEGS.items():
        i, j = seg_samples(a, b); j = min(j, len(ref), len(y)); i = min(i, j - 4096)
        r, s = ref[i:j], y[i:j]
        d = {"fmetric": fmetric(r, s), "lf_gap_db": lf_gap_db(r, s)}
        d.update(scoremod.score(r, s, SR))
        d["level_db"] = float(20 * np.log10((np.std(s) + 1e-12) / (np.std(r) + 1e-12)))
        out[k] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", type=Path, required=True); ap.add_argument("--f-wav", type=Path)
    ap.add_argument("--out", type=Path, required=True); ap.add_argument("--seed", type=int, default=98)
    ap.add_argument("--only", nargs="*"); ap.add_argument("--max-fev", type=int, default=400)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True); (a.out / "results").mkdir(exist_ok=True)
    ref = load_ref(a.ref); sc = marinas_score(); log = a.out / "evals.jsonl"
    renderer = Renderer(cache_size=4096)
    groups = REGISTRY.groups()
    allnames = sorted(n for g in groups.values() for n in g)
    configs = {"F_in_G_renderer": ([], (.27, 2.35)), "gains_wide": ([], (.05, 6.0))}
    for g, names in sorted(groups.items()):
        configs["ablate_" + g] = (sorted(names), (.27, 2.35))
    configs["G_all"] = (allnames, (.27, 2.35))
    summary = {}
    if a.f_wav:
        from scipy.io import wavfile as wf
        y = load_ref(a.f_wav)
        summary["F_archived_engine"] = {"eval": evaluate(ref, y)}
    y0 = renderer.render(sc, TimbreParams(), None, a.seed)
    summary["G0_unfitted_gains1"] = {"eval": evaluate(ref, y0)}
    for name, (names, bounds) in configs.items():
        if a.only and name not in a.only: continue
        rf = a.out / "results" / f"{name}.json"
        if rf.exists():
            summary[name] = json.loads(rf.read_text()); continue
        inner = InnerFit(ref, sc, 0, 2, seed=a.seed, renderer=renderer, gain_bounds=bounds)
        t0 = time.time()
        best, loss, stats = outer_search(inner, TimbreParams(), names, min(a.max_fev, 60 * max(1, len(names))), log, name)
        y = renderer.render(sc, best, None, a.seed)
        res = {"names": names, "gain_bounds": bounds, "train_loss_linear": loss, **stats,
               "seconds": time.time() - t0, "eval": evaluate(ref, y), "params": json.loads(best.to_json()),
               "gain_boundary_hits": gain_boundary_hits(best, bounds), "param_boundary_hits": best.boundary_hits(names),
               "seed": a.seed}
        rf.write_text(json.dumps(res, indent=1)); summary[name] = res
        wavfile.write(a.out / f"{name}.wav", SR, (32767 * np.clip(y, -.999, .999)).astype("int16"))
        print(name, round(res["eval"]["train_b01"]["fmetric"], 4), round(res["eval"]["heldout_b2"]["fmetric"], 4),
              round(res["eval"]["heldout_b3_7"]["fmetric"], 4), stats["candidates"], round(res["seconds"], 1), flush=True)
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
