"""Round 2: the best FM layers from the parameter search, each on top of the c06 anchor.

    uv run python -m candidates.build_round2 [--top 2] [--diverse 2]

Rules (user feedback after round 1): every candidate is the anchor mix c06 (Mix7 without Air:
groove, drums, bass) with only the Air/lead-role layer added, never a bare FM render; the
anchor itself is candidate r2-01; no two candidates may correlate above 0.98 (checked on the
equal-RMS clips, anchor included), and picks must also differ in parameters. Because the
anchor is built from samples cut from the original, all of round 2 carries that source audio:
the layer is the thing under test, and the anchor part is a reference_only control.
Reads scratch/search/evals.jsonl. Output: scratch/rounds/round2/candidates/.
The score in each note is the search objective (a distance, lower is closer), not "% restored".
"""
import argparse
import json
from pathlib import Path

import numpy as np

from . import build as b
from . import search as s

OUT = b.MK2 / "scratch" / "rounds" / "round2" / "candidates"
STEMS = b.MK2.parents[2] / "m28-c" / "experiments" / "stone-age-fm-mk2" / "scratch" / "stems"
BP_TICKS_PER_SEC = 440  # basic-pitch MIDI: 220 ticks per quarter at 120 BPM
MAX_CORR = 0.98


def transcribed_notes(midi):
    """Notes of a basic-pitch .mid (track 1) rescaled to the V7 tick rate used by emu_render."""
    track = b.midi_tracks(midi)[1]
    k = b.TICKS_PER_SEC / BP_TICKS_PER_SEC
    return sorted((round(t * k), key, round(d * k), v) for t, key, d, v in b.midi_notes(track))


def find_other_midi(stems_dir, original_wav):
    """The 'other' MIDI whose meta.json sha256 matches this round's original window."""
    for meta in sorted(Path(stems_dir).glob("*/meta.json")):
        m = json.loads(meta.read_text())
        if Path(m["input"]).name == "original.wav":
            return meta.parent / "midi" / "other.mid"
    raise FileNotFoundError("no stems entry for original.wav under " + str(stems_dir))
MIN_PARAM_DIST = 0.15


def vec(p):
    return np.array([(p[k] - lo) / (hi - lo) for k, (lo, hi, _, _) in s.SPACE.items()])


def unit(x):
    x = x - x.mean()
    return x / (np.linalg.norm(x) + 1e-12)


def corr(a, b_):
    return float(unit(a) @ unit(b_))


def pick(rows, render, anchors, top, diverse, pool_size=800, slack=0.4):
    """Greedy distinct picks. anchors: clips already in the round (anchor, baseline)."""
    rows = sorted(rows, key=lambda r: r["loss"])
    clips = list(anchors)
    chosen = []

    def far(row):
        return all(np.abs(vec(row["params"]) - vec(c["params"])).mean() > MIN_PARAM_DIST
                   for c in chosen)

    def ok(row, clip):
        return far(row) and all(corr(clip, c) < MAX_CORR for c in clips)

    for row in rows:
        if not far(row):
            continue
        clip = render(row["params"])
        if ok(row, clip):
            chosen.append(row)
            clips.append(clip)
        if len(chosen) == top:
            break
    extra = []
    rng = np.random.default_rng(0)
    near = [r for r in rows if r["loss"] <= rows[0]["loss"] + slack]
    pool = [near[i] for i in rng.choice(len(near), min(pool_size, len(near)), replace=False)]
    pool = [r for r in pool if far(r)]
    rendered = [(r, render(r["params"])) for r in pool]
    for _ in range(diverse):
        best = None
        for row, clip in rendered:
            if not ok(row, clip):
                continue
            d = min(1 - corr(clip, c) for c in clips)
            if best is None or d > best[0]:
                best = (d, row, clip)
        if best:
            extra.append(best[1])
            chosen.append(best[1])
            clips.append(best[2])
    return chosen[:top], chosen[top:]


def short(p):
    base = s.base_params()
    return ", ".join(f"{k}={v}" for k, v in p.items() if v != base[k])


def build_round2(samgir, out, top, diverse, stems=STEMS):
    out.mkdir(parents=True, exist_ok=True)
    cache = s.load_cache(s.SEARCH / "evals.jsonl")
    tmp = out.parent / "_t0.wav"
    orig = b.window(b.decode_original(samgir / "upload" / "sabgm_t0.ogg", tmp))
    tmp.unlink()
    r = s.Renderer(samgir)
    sc = s.Scorer(orig, r.air_stem)
    base_clip = r.render(s.base_params())
    chosen, extra = pick(list(cache.values()), r.render, [r.anchor, base_clip], top, diverse)

    def label(row):
        return (f"score {row['loss']:.2f} (band lsd {row['lsd_db']:.1f} dB, onset {row['onset_corr']:.2f}, "
                f"chroma {row['chroma_cos']:.2f}; a distance, not % restored); "
                f"layer params changed vs c11 voice: {short(row['params'])}")

    other = find_other_midi(stems, None)
    (out / "transcribed_other.mid").write_bytes(other.read_bytes())
    tnotes = transcribed_notes(other)
    C = [(r.anchor, "control", "anchor: c06 = Mix7 without Air (groove, drums, bass), no layer", True)]
    b11 = dict(sc.score(base_clip), params=s.base_params())
    C.append((base_clip, "emu", "anchor + c11 organ-darker layer at layer_gain 0.6; " + label(b11), False))
    for i, row in enumerate(chosen):
        C.append((r.render(row["params"]), "emu", f"anchor + search top {i + 1}: " + label(row), False))
    for i, row in enumerate(extra):
        C.append((r.render(row["params"]), "emu", f"anchor + diverse {i + 1}: " + label(row), False))
    # transcribed-notes layers: the c11 voice, then the first searched voice that stays distinct
    tvoices = []
    existing = [c[0] for c in C]
    wanted = [("c11 voice", dict(b11))] + [(f"search voice {i + 1}", row)
                                          for i, row in enumerate(chosen + extra)]
    done = 0
    for name, row in wanted:
        clip = r.render(row["params"], tnotes)
        if any(corr(clip, c) >= MAX_CORR for c in existing):
            continue
        existing.append(clip)
        C.append((clip, "emu",
                  f"TRANSCRIBED notes (Demucs other stem + basic-pitch, {len(tnotes)} notes vs "
                  f"{len(r.air)} in V7 MIDI) instead of V7 MIDI, {name}, same layer rules; "
                  f"V7-notes score of this voice {row['loss']:.2f}", False))
        tvoices.append(row)
        done += 1
        if done == 2:
            break
    clips, ref, target = b.finalize({f"r2-{i + 1:02d}": c[0] for i, c in enumerate(C)}, orig)
    ids = list(clips)
    worst = max(corr(clips[x], clips[y]) for i, x in enumerate(ids) for y in ids[i + 1:])
    cands = []
    for i, (_, kind, note, ro) in enumerate(C):
        cid = f"r2-{i + 1:02d}"
        b.write(out / f"{cid}.wav", clips[cid])
        cands.append(dict(id=cid, file=f"{cid}.wav", kind=kind, note=note, reference_only=ro))
    b.write(out / "original.wav", ref)
    manifest = dict(window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS),
                    reference=dict(file="original.wav"), candidates=cands,
                    loudness=dict(rms=round(target, 5),
                                  method="equal RMS over the window, common gain to avoid clipping"),
                    max_pairwise_corr=round(worst, 3),
                    note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    picked = chosen + extra
    (out / "params.json").write_text(json.dumps(
        {c["id"]: p["params"] for c, p in zip(cands[2:], picked + tvoices)}, indent=1))
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samgir", type=Path, default=b.MK2 / "scratch" / "samgir-agent")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--stems", type=Path, default=STEMS)
    ap.add_argument("--top", type=int, default=2)
    ap.add_argument("--diverse", type=int, default=2)
    a = ap.parse_args()
    m = build_round2(a.samgir, a.out, a.top, a.diverse, a.stems)
    for c in m["candidates"]:
        print(c["id"], c["note"])
    print("max pairwise corr", m["max_pairwise_corr"])


if __name__ == "__main__":
    main()
