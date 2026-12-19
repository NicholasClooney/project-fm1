"""Round 4: level and space of the high FM layer on the c06 anchor.

    uv run python -m candidates.build_round4 [--minutes 4]

Round 3 feedback: every layer was muddy, thin or harsh and "none has the volume or the airy
quality of the original for the higher notes". So the notes are fixed (cleaned transcription,
midi >= 66, the best-rated set of round 3) and only level, space and brightness change:
  level       whole-mix RMS (old) vs closed-form fit of the >1 kHz energy to the Demucs 'other' stem
  space       none, reverb + delay searched with only parameters the FM1 has, and one searched with
              pre-delay and a tail shelf (not reproducible on the device)
  brightness  c11 voice vs the best voice of the search against the 'other' stem (other_raw)
Near-duplicates (corr >= 0.98) are dropped and listed. Output scratch/rounds/round4/candidates/.
The anchor is a reference_only control.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from . import build as b
from . import build_round2 as r2
from . import build_round3 as r3
from . import search as s
from . import search_space as ss
from . import space as sp

OUT = b.MK2 / "scratch" / "rounds" / "round4" / "candidates"
STEM_WINDOW = b.MK2 / "scratch" / "search_other" / "other_t0_window.wav"
VOICE_SEARCH = b.MK2 / "scratch" / "search_other" / "other_raw.jsonl"
SAMGIR = b.MK2 / "scratch" / "samgir-agent"


def stem_target():
    """Demucs 'other' stem of the window at the build sample rate (cut earlier for the search)."""
    sr, x = wavfile.read(STEM_WINDOW)
    x = x.astype(np.float64) / 32768.0
    x = x.mean(1) if x.ndim > 1 else x
    g = np.gcd(sr, b.SR)
    x = resample_poly(x, b.SR // g, sr // g)
    return np.pad(x, (0, max(0, b.N - len(x))))[:b.N]


def best_voice(path=VOICE_SEARCH):
    return min(s.load_cache(path).values(), key=lambda r: r["loss"])["params"]


def notes_high():
    return dict(r3.note_sets())["cleaned, midi>=66"]


def context(voice=None):
    r = s.Renderer(SAMGIR)
    notes = notes_high()
    tmp = b.MK2 / "scratch" / "_t0_r4.wav"
    orig = b.window(b.decode_original(SAMGIR / "upload" / "sabgm_t0.ogg", tmp))
    tmp.unlink()
    dry = r.layer(voice or best_voice(), notes)
    return dict(dry=dry, anchor=r.anchor, target=stem_target(), mask=sp.note_mask(notes, b.N),
                scorer=s.Scorer(orig, r.air_stem))


def best_space(tag, free_only):
    rows = ss.load(ss.OUT / f"{tag}.jsonl")
    return min(rows.values(), key=lambda r: r["loss"])["params"] if rows else sp.clip_params(sp.DRY, free_only)


def build_round4(out, minutes):
    out.mkdir(parents=True, exist_ok=True)
    c11, bright = s.base_params(), best_voice()
    ctx = context(bright)
    r = s.Renderer(SAMGIR)
    notes, anchor, target, mask = notes_high(), ctx["anchor"], ctx["target"], ctx["mask"]
    for tag, free_only in (("fm1", True), ("free", False)):
        ss.run(ctx, tag, minutes, free_only)
    sp_fm1, sp_free = best_space("fm1", True), best_space("free", False)
    dry_c11, dry_br = r.layer(c11, notes), ctx["dry"]
    db = lambda g: 20 * np.log10(g)

    def fitted(dry, space, extra_db=0.0):
        wet = sp.apply_space(dry, space)
        g = sp.level_gain(wet, target, mask) * 10 ** (extra_db / 20)
        return g * wet

    E = [(anchor, "control", "anchor: c06 = Mix7 without Air (groove, drums, bass), no layer", True, None)]
    hall = sp.clip_params(dict(rt60=2.5, wet=0.9), True)  # FM1 reverb only (hall), no delay
    airy = sp.clip_params(dict(rt60=3.5, wet=1.0, predelay=0.04, shelf_db=6))  # pre-delay and shelf: not on FM1
    spec = [
        ("c11 voice, old level (RMS 0.6 of the anchor), dry: round 3 r3-06 repro", dry_c11, None, None, None),
        ("c11 voice, level fitted, FM1 searched reverb + delay", dry_c11, sp_fm1, 0.0, sp_fm1),
        ("bright searched voice, level fitted, dry", dry_br, sp.DRY, 0.0, None),
        ("bright searched voice, level fitted, FM1 searched reverb + delay", dry_br, sp_fm1, 0.0, sp_fm1),
        ("bright searched voice, level fitted, FM1 long hall reverb (rt60 2.5 s, wet 0.9)", dry_br, hall, 0.0, hall),
        ("bright searched voice, level fitted +6 dB, FM1 long hall reverb", dry_br, hall, 6.0, hall),
        ("c11 voice, level fitted +6 dB, FM1 long hall reverb", dry_c11, hall, 6.0, hall),
        ("bright searched voice, level fitted, airy: pre-delay 40 ms, rt60 3.5 s, bright tail (NOT on FM1)", dry_br, airy, 0.0, airy),
        ("bright searched voice, level fitted, searched pre-delay + bright tail (NOT on FM1)", dry_br, sp_free, 0.0, sp_free),
    ]
    kept, dropped, params = [anchor], [], {}
    for name, dry, space, extra, show in spec:
        layer = dry if space is None else fitted(dry, space, extra)
        clip = anchor + layer
        c = max(r2.corr(clip, k) for k in kept)
        if c >= r2.MAX_CORR:
            dropped.append((name, f"corr {c:.3f}"))
            continue
        kept.append(clip)
        hi = np.sqrt(sp.hi_energy(layer, mask=mask) / sp.hi_energy(target, mask=mask))
        info = f"; layer/stem high-band amplitude {hi:.2f} ({db(hi):+.1f} dB)"
        E.append((clip, "emu", f"anchor + {name}{info}", False, dict(space=show or sp.DRY, extra_db=extra)))
    clips, ref, tgt = b.finalize({f"r4-{i + 1:02d}": c[0] for i, c in enumerate(E)}, b.window(b.decode_original(
        SAMGIR / "upload" / "sabgm_t0.ogg", out.parent / "_o.wav")))
    (out.parent / "_o.wav").unlink()
    ids = list(clips)
    worst = max(r2.corr(clips[x], clips[y]) for i, x in enumerate(ids) for y in ids[i + 1:])
    cands = []
    for i, (_, kind, note, ro, p) in enumerate(E):
        cid = f"r4-{i + 1:02d}"
        b.write(out / f"{cid}.wav", clips[cid])
        cands.append(dict(id=cid, file=f"{cid}.wav", kind=kind, note=note, reference_only=ro))
        params[cid] = p
    b.write(out / "original.wav", ref)
    manifest = dict(window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS),
                    reference=dict(file="original.wav"), candidates=cands,
                    loudness=dict(rms=round(tgt, 5), method="equal RMS over the window, common gain to avoid clipping"),
                    max_pairwise_corr=round(worst, 3), dropped=[list(d) for d in dropped],
                    note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    (out / "params.json").write_text(json.dumps(dict(params=params, bright_voice=bright, fm1_space=sp_fm1,
                                                      free_space=sp_free), indent=1))
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--minutes", type=float, default=4)
    a = ap.parse_args()
    m = build_round4(a.out, a.minutes)
    for c in m["candidates"]:
        print(c["id"], c["note"])
    print("dropped:", m["dropped"], "\nmax pairwise corr", m["max_pairwise_corr"])


if __name__ == "__main__":
    main()
