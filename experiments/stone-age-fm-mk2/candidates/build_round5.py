"""Round 5: more and better reverb on the c11 layer, picked from the sweep (candidates.sweep_reverb).

    uv run python -m candidates.build_round5 [--out scratch/rounds/round5/candidates]

Candidates: r4-08 as control, CC_PICKS sweep cells that the FM1 CCs could reproduce (unverified on
hardware), OTHER_PICKS best of the rest (pre-delay, send high-pass or long decay: NOT on the FM1),
and the best cell on the synthetic anchor (FM drums and bass). Picks go by composite score
(ear model ranks, never quality) with pairwise correlation below r2.MAX_CORR. Page format as round 4.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from . import build as b
from . import build_round2 as r2
from . import space as sp
from . import sweep_reverb as w

OUT = b.MK2 / "scratch" / "rounds" / "round5" / "candidates"
SYNTH = b.MK2 / "scratch" / "synthetic-anchor" / "synthetic-anchor.wav"
CC_PICKS, OTHER_PICKS = 4, 3
MARKER = ".built-by-build_round5"


def check_target(out, force):
    """Refuse to write into a round dir that holds ratings or a mapping this script did not create."""
    rd = out.parent
    foreign = [n for n in ("mapping.json", "results.json") if (rd / n).exists()]
    if foreign and not (rd / MARKER).exists() and not force:
        raise SystemExit(f"{rd} has {', '.join(foreign)} not written for a build_round5 round (build_rounds.py "
                         "also writes rounds 5 to 7). Pass --out elsewhere or --force to overwrite.")


def pick(rows, clip_of, kept, n, want):
    """Greedy: best composite first, keep if corr with everything kept stays below MAX_CORR."""
    out = []
    for r in rows:
        if len(out) == n:
            break
        if not want(r):
            continue
        clip = clip_of(r["cell"])
        if all(r2.corr(clip, k) < r2.MAX_CORR for k in kept):
            kept.append(clip)
            out.append(r)
    return out


def describe(c):
    s = f"rt60 {c['rt60']} s, wet {c['wet']}, pre-delay {int(c['predelay'] * 1000)} ms"
    s += f", send HPF {c['send_hpf']} Hz" if c["send_hpf"] else ""
    s += f", layer HPF {c['layer_hpf']} Hz" if c["layer_hpf"] else ""
    return s + f", +{c['extra_db']:g} dB"


def build_round5(out, force=False):
    check_target(out, force)
    cells = w.load(w.OUT / "cells.jsonl")
    if not cells:
        raise SystemExit("no sweep cells: run `uv run python -m candidates.sweep_reverb` first")
    out.mkdir(parents=True, exist_ok=True)
    (out.parent / MARKER).write_text("written by candidates.build_round5\n")
    ctx = w.context()
    rows = sorted(cells.values(), key=lambda r: -r["composite"])
    layer_of = lambda c: w.render_layer(ctx["dry"], c, ctx["target"], ctx["mask"])
    clip_of = lambda c: ctx["anchor"] + layer_of(c)
    kept = [clip_of(w.CONTROL)]
    cc = pick(rows, clip_of, kept, CC_PICKS, lambda r: r["fm1"] != "no")
    other = pick(rows, clip_of, kept, OTHER_PICKS, lambda r: r["fm1"] == "no")
    chosen = sorted(cc + other, key=lambda r: -r["composite"])
    synth = b.read_mono(SYNTH)
    synth = np.pad(synth, (0, max(0, b.N - len(synth))))[:b.N]
    best = chosen[0]
    E = [("control: r4-08 repro (" + describe(w.CONTROL) + ")", clip_of(w.CONTROL), w.CONTROL, "cc", True)]
    for r in chosen:
        E.append((describe(r["cell"]), clip_of(r["cell"]), r["cell"], r["fm1"], False))
    E.append(("SYNTHETIC ANCHOR + best layer (" + describe(best["cell"]) + ")", synth + layer_of(best["cell"]),
              best["cell"], best["fm1"], False))
    clips, ref, tgt = b.finalize({f"r5-{i + 1:02d}": e[1] for i, e in enumerate(E)}, ctx["orig"])
    cands, params = [], {}
    for i, (note, _, cell, fm1, ctl) in enumerate(E):
        cid = f"r5-{i + 1:02d}"
        b.write(out / f"{cid}.wav", clips[cid])
        row = cells[w.key_of(cell)]
        cands.append(dict(id=cid, file=f"{cid}.wav", kind="control" if ctl else "emu", reference_only=False,
                          note=f"{note}; FM1 CC reproducible (unverified): {fm1}; ear {row['ear']:.2f} composite {row['composite']:.2f}"))
        params[cid] = dict(cell=cell, fm1=fm1, ear=row["ear"], hb_db=row["hb_db"], tail_db=row["tail_db"], mud_db=row["mud_db"])
    b.write(out / "original.wav", ref)
    ids = list(clips)
    worst = max(r2.corr(clips[x], clips[y]) for i, x in enumerate(ids) for y in ids[i + 1:])
    manifest = dict(window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS), reference=dict(file="original.wav"),
                    candidates=cands, loudness=dict(rms=round(tgt, 5), method="equal RMS over the window, common gain to avoid clipping"),
                    max_pairwise_corr=round(worst, 3), dropped=[], note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    (out / "params.json").write_text(json.dumps(params, indent=1))
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--force", action="store_true", help="overwrite a round dir this script did not create")
    a = ap.parse_args()
    m = build_round5(a.out, a.force)
    for c in m["candidates"]:
        print(c["id"], c["note"])
    print("max pairwise corr", m["max_pairwise_corr"])


if __name__ == "__main__":
    main()
