"""Rounds 5 to 7: the anchor c06 plus one FM layer, V7 notes next to transcribed notes.

    uv run python -m candidates.build_rounds [--rounds 5 6 7] [--transcribed PATH]

Every candidate is the anchor mix c06 (Mix7 without Air: groove, drums, bass; reference_only
samples) with only the Air-role layer added. The anchor is candidate 01 of each round. No bare FM
renders. Variants are spread out on purpose: a pick is dropped when its full mix correlates above
0.98 with an accepted clip, or its layer's band spectrogram is under 2 dB from an accepted one (waveform correlation of
layers that share notes is above 0.99 whatever the voice, so it cannot measure audibility), and picks are chosen farthest-first.

  round 5: search top (scored against the Demucs 'other' stem), 8 spread layers, V7 MIDI notes
  round 6: 4 of those parameter sets, each as a V7 version and a transcribed-notes version
  round 7: 4 existing voice families (pad, lead, organ-reedier, deep-organ), V7 and transcribed

Transcribed notes: --transcribed (worker-A schema start_s/dur_s/midi/vel) or, when absent,
scratch/notes/air_transcribed.json, else the basic-pitch 'other' MIDI. Output:
scratch/rounds/roundN/candidates/ in the review page layout (manifest.json, original.wav, wavs,
params.json). Notes are hidden descriptions; the page shuffles labels.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from . import build as b
from . import build_round2 as r2
from . import search as s
from . import search_other as so

ROUNDS = b.MK2 / "scratch" / "rounds"
NOTES = b.MK2 / "scratch" / "notes"
MAX_CORR_MIX = 0.98
MIN_SPEC_DB = 2.0
FAMILIES = {"pad": ("pad.vced", 1.2), "lead": ("lead.vced", 0.6),
            "organ-reedier": ("organ-reedier.vced", 0.9), "deep-organ": ("deep-organ.vced", 2.0)}


def corr(a, c):
    return r2.corr(a, c)


def spec_dist(x, y):
    """Mean absolute difference (dB) of the 2048-point band spectrograms: a timbre/envelope distance.
    Layers that share notes correlate above 0.99 as waveforms whatever the voice, so waveform
    correlation says nothing about audibility; this does."""
    return float(np.abs(np.maximum(x, -60) - np.maximum(y, -60)).mean())


def spread_pick(rows, feat_of, n, pool=800, max_loss=3.0, min_db=MIN_SPEC_DB, seed=0):
    """Farthest-first picks (spectral distance) from a random pool of decent rows. The best row
    seeds the set; every later pick must be at least `min_db` from all accepted ones."""
    rows = sorted(rows, key=lambda r: r["loss"])
    good = [r for r in rows if r["loss"] <= max_loss]
    rng = np.random.default_rng(seed)
    sub = [good[i] for i in rng.choice(len(good), min(pool, len(good)), replace=False)]
    cand = [rows[0]] + [r for r in sub if r is not rows[0]]
    feats = [feat_of(r["params"]) for r in cand]
    chosen = [0]
    while len(chosen) < n:
        best = None
        for i in range(len(cand)):
            if i in chosen:
                continue
            d = min(spec_dist(feats[i], feats[j]) for j in chosen)
            if d >= min_db and (best is None or d > best[0]):
                best = (d, i)
        if best is None:
            break
        chosen.append(best[1])
    return [cand[i] for i in chosen]


def load_transcribed(path, samgir):
    if path is None:
        cand = NOTES / "air_transcribed.json"
        path = cand if cand.exists() else None
    if path is not None:
        return so.notes_from_json(path), f"worker-A notes {Path(path).name}"
    other = so.find_stem(name="other").parent.parent / "midi" / "other.mid"
    return r2.transcribed_notes(other), "basic-pitch 'other' MIDI (fallback)"


def write_round(out, entries, orig, anchor):
    """entries: [(clip, kind, note, reference_only, params|None)]; drops near-duplicates."""
    out.mkdir(parents=True, exist_ok=True)
    kept, dropped = [], []
    for e in entries:
        dup = [k for k in kept if k[0] is not anchor and e[0] is not anchor
               and corr(e[0], k[0]) > MAX_CORR_MIX]
        (dropped if dup else kept).append(e)
    clips, ref, target = b.finalize({f"{i}": e[0] for i, e in enumerate(kept)}, orig)
    ids = [f"r{out.parent.name[5:]}-{i + 1:02d}" for i in range(len(kept))]
    cands, params = [], {}
    for cid, e, k in zip(ids, kept, clips):
        b.write(out / f"{cid}.wav", clips[k])
        cands.append(dict(id=cid, file=f"{cid}.wav", kind=e[1], note=e[2], reference_only=e[3]))
        if e[4] is not None:
            params[cid] = e[4]
    b.write(out / "original.wav", ref)
    mix = [clips[k] for k in clips]
    worst = max((corr(x, y) for i, x in enumerate(mix) for y in mix[i + 1:]), default=0)
    manifest = dict(window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS),
                    reference=dict(file="original.wav"), candidates=cands,
                    loudness=dict(rms=round(target, 5),
                                  method="equal RMS over the window, common gain to avoid clipping"),
                    max_pairwise_corr=round(worst, 3), dropped_near_duplicates=len(dropped),
                    note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    (out / "params.json").write_text(json.dumps(params, indent=1))
    return manifest


DEFAULT_ROUNDS = [5, 6, 7]  # rounds 3 and 4 are build_round3 and build_round4


def build_rounds(samgir, rounds, transcribed, search_tag="v7"):
    r = s.Renderer(samgir)
    tmp = ROUNDS / "_t0.wav"
    ROUNDS.mkdir(parents=True, exist_ok=True)
    orig = b.window(b.decode_original(samgir / "upload" / "sabgm_t0.ogg", tmp))
    tmp.unlink()
    tnotes, tsrc = load_transcribed(transcribed, samgir)
    cache = s.load_cache(so.OUT / f"{search_tag}.jsonl")
    if not cache:
        raise SystemExit(f"no search results in {so.OUT / (search_tag + '.jsonl')}; run candidates.search_other first")
    sc = s.Scorer(so.load_stem(so.find_stem()))
    anchor_entry = (r.anchor, "control", "anchor: c06 = Mix7 without Air (groove, drums, bass), no layer", True, None)

    def layer_v7(p):
        return r.layer(p)

    def txt(row, tag, notes_name):
        return (f"anchor + {tag}, {notes_name}; score {row['loss']:.2f} vs Demucs other stem "
                f"(band lsd {row['lsd_db']:.1f} dB, onset {row['onset_corr']:.2f}, chroma "
                f"{row['chroma_cos']:.2f}; a distance, not % restored); params changed vs c11: "
                f"{r2.short(row['params'])}")

    picks = spread_pick(list(cache.values()),
                        lambda p: sc.features(layer_v7(p))["db"][2048], 8)
    info = {}
    if 5 in rounds:
        E = [anchor_entry]
        for i, row in enumerate(picks):
            E.append((r.anchor + layer_v7(row["params"]), "emu", txt(row, f"spread pick {i + 1}", "V7 MIDI notes"),
                      False, row["params"]))
        info[5] = write_round(ROUNDS / "round5" / "candidates", E, orig, r.anchor)
    if 6 in rounds:
        E = [anchor_entry]
        for i, row in enumerate(picks[:4]):
            E.append((r.anchor + layer_v7(row["params"]), "emu", txt(row, f"pair {i + 1}", "V7 MIDI notes"),
                      False, row["params"]))
            E.append((r.anchor + r.layer(row["params"], tnotes), "emu",
                      txt(row, f"pair {i + 1}", f"TRANSCRIBED notes ({len(tnotes)} vs {len(r.air)}; {tsrc})"),
                      False, row["params"]))
        info[6] = write_round(ROUNDS / "round6" / "candidates", E, orig, r.anchor)
    if 7 in rounds:
        E = [anchor_entry]
        rms_a = b.rms(r.anchor)
        for name, (voice, dur) in FAMILIES.items():
            for notes, nname in ((r.air, "V7 MIDI notes"), (tnotes, f"TRANSCRIBED notes ({tsrc})")):
                lay = b.match(b.emu_render(notes, voice, dur, b.SECONDS), 1)
                lay = b.match(lay, rms_a * 0.6)
                E.append((r.anchor + lay, "emu", f"anchor + voice family {name} (note length x{dur}), {nname}; "
                          f"layer gain 0.6", False, dict(voice=voice, air_dur=dur, layer_gain=0.6)))
        info[7] = write_round(ROUNDS / "round7" / "candidates", E, orig, r.anchor)
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samgir", type=Path, default=b.MK2 / "scratch" / "samgir-agent")
    ap.add_argument("--rounds", type=int, nargs="+", default=DEFAULT_ROUNDS)
    ap.add_argument("--transcribed", type=Path, default=None)
    ap.add_argument("--search-tag", default="v7")
    a = ap.parse_args()
    for n, m in build_rounds(a.samgir, a.rounds, a.transcribed, a.search_tag).items():
        print(f"round {n}: {len(m['candidates'])} candidates, max corr {m['max_pairwise_corr']}, "
              f"dropped {m['dropped_near_duplicates']}")
        for c in m["candidates"]:
            print(" ", c["id"], c["note"][:150])


if __name__ == "__main__":
    main()
