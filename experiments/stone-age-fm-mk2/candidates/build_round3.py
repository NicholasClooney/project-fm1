"""Round 3: the same FM layer on the c06 anchor, fed with V7, raw and cleaned transcribed notes.

    uv run python -m candidates.build_round3 [--voices 2]

Every candidate is the anchor c06 (Mix7 without Air) plus the Air-role layer; only the notes of
the layer change (V7 Air; raw basic-pitch notes of the Demucs "other" stem; the same notes after
tools/cleanup_notes.py; each as "all other" and "midi >= 66 only"). Voices: the c11 voice and
the best searched voice. Near-duplicates (corr >= 0.98 against any clip already in the round,
anchor included) are dropped and listed. Reads scratch/search/evals.jsonl and scratch/stems.
Output: scratch/rounds/round3/candidates/. The anchor is reference_only.
"""
import argparse
import json
import sys
from pathlib import Path

from . import build as b
from . import build_round2 as r2
from . import search as s

sys.path.insert(0, str(b.MK2 / "tools"))
import cleanup_notes as cn  # noqa: E402
import crosscheck as cc  # noqa: E402

OUT = b.MK2 / "scratch" / "rounds" / "round3" / "candidates"
NAME = "sabgm_t0"


def to_ticks(notes):
    """Notes in seconds from the start of the ogg -> window ticks, only those that start in the window."""
    k = b.TICKS_PER_SEC
    return sorted((round((n["start_s"] - cc.WIN_START) * k), n["midi"], round(n["dur_s"] * k), n["vel"])
                  for n in notes if cc.WIN_START <= n["start_s"] < cc.WIN_START + cc.WIN_LEN)


def note_sets(p=None):
    p = p or cn.Params()
    index = json.loads((cn.STEMS / "index.json").read_text())
    raw = cn.raw_notes(cn.STEMS / index[NAME], "other")
    cleaned = cn.load_cleaned(NAME, "other", p, index=index)
    hi = lambda ns: [n for n in ns if n["midi"] >= cc.SPLIT]
    return [("raw, all other", to_ticks(raw)), ("cleaned, all other", to_ticks(cleaned)),
            ("raw, midi>=66", to_ticks(hi(raw))), ("cleaned, midi>=66", to_ticks(hi(cleaned)))]


def build_round3(samgir, out, voices, p=None):
    out.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / "_t0.wav"
    orig = b.window(b.decode_original(samgir / "upload" / "sabgm_t0.ogg", tmp))
    tmp.unlink()
    r = s.Renderer(samgir)
    rows = sorted(s.load_cache(s.SEARCH / "evals.jsonl").values(), key=lambda x: x["loss"])
    vlist = [("c11 voice", s.base_params())]
    for row in rows:
        if len(vlist) >= voices:
            break
        if all(
            abs(r2.vec(row["params"]) - r2.vec(v)).mean() > r2.MIN_PARAM_DIST for _, v in vlist):
            vlist.append(("search top voice", row["params"]))
    v7_in = [n for n in r.air if n[0] / b.TICKS_PER_SEC < b.SECONDS]
    sets = [("V7 Air notes", v7_in)] + note_sets(p)
    C = [(r.anchor, "control", "anchor: c06 = Mix7 without Air (groove, drums, bass), no layer", True)]
    kept, dropped = [r.anchor], []
    for vname, params in vlist:
        for sname, notes in sets:
            if not notes:
                dropped.append((vname, sname, "no notes"))
                continue
            clip = r.render(params, notes)
            c = max(r2.corr(clip, k) for k in kept)
            if c >= r2.MAX_CORR:
                dropped.append((vname, sname, f"corr {c:.3f}"))
                continue
            kept.append(clip)
            C.append((clip, "emu", f"anchor + layer {vname} on {sname}, {len(notes)} notes; "
                      "layer rules as round 2", False))
    clips, ref, target = b.finalize({f"r3-{i + 1:02d}": c[0] for i, c in enumerate(C)}, orig)
    ids = list(clips)
    worst = max(r2.corr(clips[x], clips[y]) for i, x in enumerate(ids) for y in ids[i + 1:])
    cands = []
    for i, (_, kind, note, ro) in enumerate(C):
        cid = f"r3-{i + 1:02d}"
        b.write(out / f"{cid}.wav", clips[cid])
        cands.append(dict(id=cid, file=f"{cid}.wav", kind=kind, note=note, reference_only=ro))
    b.write(out / "original.wav", ref)
    manifest = dict(window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS),
                    reference=dict(file="original.wav"), candidates=cands,
                    loudness=dict(rms=round(target, 5), method="equal RMS over the window, common gain to avoid clipping"),
                    max_pairwise_corr=round(worst, 3), dropped=[list(d) for d in dropped],
                    note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samgir", type=Path, default=b.MK2 / "scratch" / "samgir-agent")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--voices", type=int, default=2)
    a = ap.parse_args()
    m = build_round3(a.samgir, a.out, a.voices)
    for c in m["candidates"]:
        print(c["id"], c["note"])
    print("dropped:", m["dropped"])
    print("max pairwise corr", m["max_pairwise_corr"])


if __name__ == "__main__":
    main()
