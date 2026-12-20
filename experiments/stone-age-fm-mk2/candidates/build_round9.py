"""Round 9: voices searched under the r4-08 reverb (candidates.search_other_reverb), as a review round.

    uv run python -m candidates.build_round9 [--out scratch/rounds/round9/candidates] [--pool 400]

Takes the POOL best points of scratch/search_other/other_reverb.jsonl, renders each exactly as r4-08
was made (V7 cleaned notes midi >= 66 on the c06 anchor, hall reverb rt60 2.5 s wet 0.9, level fitted
to the >1 kHz energy of the Demucs 'other' stem, +6 dB), and ranks them with the ridge ear model
(ranking only, never quality). Kept: ear above the r4-08 control and pairwise correlation below
r2.MAX_CORR with the control and with each other. Without any, nothing is built and the verdict says so.
Round 9 because build_rounds.py owns rounds 5 to 7 and the sweep's reverb round (build_round5) is 5.
Writes scratch/rounds/round9/candidates (manifest.json, original.wav, wavs, params.json) and
scratch/m29/ranking.json (all pool rows).
"""
import argparse
import json
from pathlib import Path

from . import build as b
from . import build_round2 as r2
from . import build_round4 as r4
from . import search as s
from . import search_other_reverb as sor
from . import space as sp
from . import sweep_reverb as w

OUT = b.MK2 / "scratch" / "rounds" / "round9" / "candidates"
RANKING = b.MK2 / "scratch" / "m29" / "ranking.json"
CACHE = b.MK2 / "scratch" / "search_other" / f"{sor.TAG}.jsonl"
MARKER = ".built-by-build_round9"
POOL, MAX_KEEP = 400, 6


def select(rows, clip_of, control_clip, control_ear, max_keep=MAX_KEEP):
    """rows sorted by ear, best first. Greedy: ear above the control, corr below MAX_CORR with all kept."""
    kept_clips, out = [control_clip], []
    for r in rows:
        if len(out) == max_keep or r["ear"] <= control_ear:
            break
        clip = clip_of(r)
        if all(r2.corr(clip, k) < r2.MAX_CORR for k in kept_clips):
            kept_clips.append(clip)
            out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--pool", type=int, default=POOL)
    a = ap.parse_args()
    cache = s.load_cache(CACHE)
    top = sorted(cache.values(), key=lambda r: r["loss"])[:a.pool]
    ctx, ear = w.context(), w.ear_scorer()
    notes = r4.notes_high()
    r = s.Renderer(r4.SAMGIR)
    gap = ~ctx["notes_mask"]

    def clip_for(params):
        layer = w.render_layer(r.layer(params, notes), w.CONTROL, ctx["target"], ctx["mask"])
        return b.match(ctx["anchor"] + layer, b.rms(ctx["orig"]))

    ctl_clip = clip_for(s.base_params())
    ctl_ear = ear(ctl_clip, ctx["orig"])
    rows = []
    for t in top:
        clip = clip_for(t["params"])
        m = w.match_metrics(clip, ctx["orig"], ctx["notes_mask"], gap)
        rows.append(dict(key=t["key"], loss=t["loss"], ear=ear(clip, ctx["orig"]), params=t["params"], **m,
                         composite=w.composite(ear(clip, ctx["orig"]), m)))
    rows.sort(key=lambda x: -x["ear"])
    RANKING.parent.mkdir(parents=True, exist_ok=True)
    RANKING.write_text(json.dumps(dict(control_ear=ctl_ear, rows=rows), indent=1))
    print(f"control r4-08 ear {ctl_ear:.2f}; pool {len(rows)}, best ear {rows[0]['ear']:.2f}, "
          f"{sum(x['ear'] > ctl_ear for x in rows)} above control")
    chosen = select(rows, lambda x: clip_for(x["params"]), ctl_clip, ctl_ear)
    if not chosen:
        print("no audibly different improvement: nothing above the control ear score with corr < "
              f"{r2.MAX_CORR}; no round built")
        return
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    (out.parent / MARKER).write_text("written by candidates.build_round9\n")
    E = [("control: r4-08 repro (c11 voice, hall rt60 2.5 s, +6 dB)", ctl_clip, None, ctl_ear, True)]
    for x in chosen:
        E.append((f"searched voice under r4-08 reverb, loss {x['loss']:.3f}", clip_for(x["params"]), x["params"],
                  x["ear"], False))
    clips, ref, tgt = b.finalize({f"r9-{i + 1:02d}": e[1] for i, e in enumerate(E)}, ctx["orig"])
    cands, params = [], {}
    for i, (note, _, p, e, ctl) in enumerate(E):
        cid = f"r9-{i + 1:02d}"
        b.write(out / f"{cid}.wav", clips[cid])
        cands.append(dict(id=cid, file=f"{cid}.wav", kind="control" if ctl else "emu", reference_only=False,
                          note=f"{note}; FM1 CC reproducible (unverified): cc; ear {e:.2f}"))
        params[cid] = dict(voice=p, ear=e)
    b.write(out / "original.wav", ref)
    ids = list(clips)
    worst = max(r2.corr(clips[x], clips[y]) for i, x in enumerate(ids) for y in ids[i + 1:])
    manifest = dict(window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS), reference=dict(file="original.wav"),
                    candidates=cands, loudness=dict(rms=round(tgt, 5), method="equal RMS over the window, common gain to avoid clipping"),
                    max_pairwise_corr=round(worst, 3), dropped=[], note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    (out / "params.json").write_text(json.dumps(params, indent=1))
    for c in cands:
        print(c["id"], c["note"])
    print("max pairwise corr", manifest["max_pairwise_corr"])


if __name__ == "__main__":
    main()
