"""Pick candidates from a finished search: one balanced base plus variants that differ on ONE axis by a clear step.

    uv run python -m axes.pick --tag axes [--out scratch/axes/candidates]

Reads scratch/axes/<tag>.jsonl, writes the Pareto set to scratch/axes/<tag>.pareto.json, renders the base and the
one-axis variants (anchor + stereo layer, equal RMS to the original window) as wavs, adds the basic-pitch
transcription match against the stem and the scores on held-out windows. Audio stays in scratch/ (never in git).
A 'clear step' is the STEP table of axes.pareto (assumed audible, to be confirmed by the user's ears).
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from candidates import build as b
from candidates import build_round4 as r4

from . import heldout, pareto, search as ax, targets, transcribe
from . import scores as sc
from . import params as pm

TOLS = (0.25, 0.5, 1.0)  # how far the other axes may move, in steps; widened until each axis has a variant
POOL = 5000


def choose(rows):
    """(base, {axis: row or None}, front). Pure: rows are cache rows."""
    rows = ax.usable(rows)
    fr = pareto.front(rows)
    base = pareto.balanced(fr, pareto.STEP)
    pool = fr + sorted(rows, key=lambda r: sum(r["scores"][a] / pareto.STEP[a] for a in sc.AXES))[:POOL]
    picks = {a: None for a in sc.AXES}
    for tol in TOLS:
        for a, r in pareto.pick_steps(base, pool, tol=tol).items():
            if picks[a] is None and r is not None:
                picks[a] = r
    return base, picks, fr


def write_stereo(path, lr):
    wavfile.write(path, b.SR, (np.clip(lr.T, -1, 1) * 32767).astype(np.int16))


def render_all(entries, renderer, notes, orig_lr):
    """entries: [(id, params)] -> ({id: layer (2,n)}, {id: clip (2,n)}), clips at the original's RMS, common gain."""
    layers = {i: pm.heard(renderer, p, notes) for i, p in entries}
    clips = {i: renderer.anchor[None, :] + x for i, x in layers.items()}
    target = np.sqrt(np.mean(orig_lr ** 2))
    clips = {i: c * target / (np.sqrt(np.mean(c ** 2)) + 1e-12) for i, c in clips.items()}
    peak = max(np.abs(c).max() for c in clips.values())
    g = min(1.0, 0.98 / peak)
    return layers, {i: c * g for i, c in clips.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="axes")
    ap.add_argument("--out", type=Path, default=ax.OUT / "candidates")
    ap.add_argument("--no-transcribe", action="store_true")
    ap.add_argument("--no-heldout", action="store_true")
    ap.add_argument("--targets", type=Path, default=None, help="folder of averaged single-note targets (docs/technical/timbre-targets.md)")
    a = ap.parse_args()
    cache = ax.load_cache(ax.OUT / f"{a.tag}.jsonl")
    base, picks, fr = choose(list(cache.values()))
    (ax.OUT / f"{a.tag}.pareto.json").write_text(json.dumps(fr, indent=1))
    entries = [("base", base["params"])] + [(f"{k}-step", r["params"]) for k, r in picks.items() if r]
    rows = dict(base=base, **{f"{k}-step": r for k, r in picks.items() if r})
    r, target, notes = ax.load_context()
    tmp = b.MK2 / "scratch" / "_o_pick.wav"
    from . import stereo
    orig = stereo.decode_lr(r4.SAMGIR / "upload" / "sabgm_t0.ogg", tmp)
    tmp.unlink()
    layers, clips = render_all(entries, r, notes, orig)
    a.out.mkdir(parents=True, exist_ok=True)
    ref_notes = ax.load_notes()
    hctx = None if a.no_heldout else heldout.contexts(r4.SAMGIR, r4.SAMGIR / "upload" / "sabgm_t0.ogg",
                                                       b.MK2 / "scratch" / "stems" / json.loads((b.MK2 / "scratch" / "stems" / "index.json").read_text())["sabgm_t0"])
    report = {}
    for i, p in entries:
        write_stereo(a.out / f"{i}.wav", clips[i])
        row = dict(params=p, scores=rows[i]["scores"], details=rows[i]["details"])
        if not a.no_transcribe:
            row["transcription"] = transcribe.transcription_match(layers[i], ref_notes)[0]
        if a.targets:
            row["targets"] = {g: targets.timbre_distance(p, a.targets, (g,)) for g in targets.GRADES}
        if hctx:
            row["heldout"] = heldout.score(hctx, p)
        report[i] = row
        print(i, {k: round(v, 3) for k, v in row["scores"].items()}, flush=True)
    write_stereo(a.out / "original.wav", orig)
    (a.out / "report.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
