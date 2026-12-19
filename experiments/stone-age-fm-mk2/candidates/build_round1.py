"""Round 1: single-variable FM variants around c11, plus the c06 anchor.

    <python with numpy+scipy> -m candidates.build_round1 [--samgir DIR] [--out DIR]

c11 = organ-darker Air (notes x1.5) + bass Dry (x1.0) + synthesised kick/tick, from
candidates.build. Each variant changes ONE thing about the Air voice (or its notes) and
keeps the rest, the same window and the same equal-RMS match. No source audio is used
except the labelled reference_only anchor (c06 = Mix7 without Air).
Output: scratch/rounds/round1/candidates/{original.wav,r1-NN.wav,manifest.json}.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from . import build as b

OUT = b.MK2 / "scratch" / "rounds" / "round1" / "candidates"


def edit_voice(name, fn):
    v = bytearray((b.VOICES / name).read_bytes())
    fn(v)
    return bytes(v)


def op_field(v, op_index, off, value=None, delta=None):
    i = op_index * 21 + off
    v[i] = value if value is not None else max(0, min(99, v[i] + delta))


OUT_LEVEL, DETUNE = 16, 20
# organ-darker is six additive carriers (algorithm 32), harmonics x0.5 1 1 2 3 4 for chunks 0..5.
HIGH = (3, 4, 5)  # harmonics 2, 3, 4


def bright(delta):
    def f(v):
        for i in HIGH:
            op_field(v, i, OUT_LEVEL, delta=delta)
    return f


def detune_wide(v):
    for i in range(6):
        op_field(v, i, DETUNE, value=14 if i % 2 == 0 else 0)


def detune_none(v):
    for i in range(6):
        op_field(v, i, DETUNE, value=7)


def fewer_ops(v):
    for i in (3, 4, 5):  # keep harmonics 0.5, 1, 1
        op_field(v, i, OUT_LEVEL, value=0)


def build_round1(samgir, out):
    out.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / "_t0_22k.wav"
    orig = b.window(b.decode_original(samgir / "upload" / "sabgm_t0.ogg", tmp))
    tmp.unlink()
    v7 = {n: b.window(b.read_mono(samgir / "V7" / f"{n}.wav"), 0) for n in ("Air", "Mix7")}
    tracks = b.midi_tracks(samgir / "V7" / "Mix7.mid")
    notes = dict(zip(("Air", "Dry", "Hands", "Low"), (b.midi_notes(t) for t in tracks[1:5])))
    kit = b.synth_drums(notes["Low"], notes["Hands"], 1)
    secs = b.SECONDS
    base_air = (b.VOICES / "organ-darker.vced").read_bytes()
    dry = b.match(b.emu_render(notes["Dry"], "bass.vced", 1.0, secs), 1)

    def mix(air_voice=base_air, air_dur=1.5, octave_layer=False):
        a = b.match(b.emu_render(notes["Air"], air_voice, air_dur, secs), 1)
        if octave_layer:
            up = [(t, k + 12, d, v) for t, k, d, v in notes["Air"]]
            a = a + 0.5 * b.match(b.emu_render(up, air_voice, air_dur, secs), 1)
        return a * 0.6 + dry * 0.4 + kit * 0.5

    C = [
        (v7["Mix7"] - v7["Air"], "control", "anchor: c06, Mix7 without Air (copied sample-based control)", True),
        (mix(), "emu", "baseline c11 repro: organ-darker Air x1.5, bass Dry, synth drums", False),
        (mix(edit_voice("organ-darker.vced", bright(+15))), "emu",
         "variable brightness UP: harmonics 2,3,4 output level +15 vs c11", False),
        (mix(edit_voice("organ-darker.vced", bright(-20))), "emu",
         "variable brightness DOWN: harmonics 2,3,4 output level -20 vs c11", False),
        (mix(air_dur=0.75), "emu", "variable decay SHORTER: Air note length x0.75 (c11 x1.5)", False),
        (mix(air_dur=3.0), "emu", "variable decay LONGER: Air note length x3.0 (c11 x1.5)", False),
        (mix(edit_voice("organ-darker.vced", detune_wide)), "emu",
         "variable detune WIDE: operator detune alternating 14/0 (c11 about 7)", False),
        (mix(edit_voice("organ-darker.vced", detune_none)), "emu",
         "variable detune NONE: all operator detune 7 (c11 spread 6-8)", False),
        (mix(edit_voice("organ-darker.vced", fewer_ops)), "emu",
         "variable layers FEWER: 3 of 6 operators (harmonics 0.5,1,1)", False),
        (mix(octave_layer=True), "emu",
         "variable layers MORE: second Air part an octave up at half level", False),
    ]
    clips, ref, target = b.finalize({f"r1-{i + 1:02d}": c[0] for i, c in enumerate(C)}, orig)
    cands = []
    for i, (_, kind, note, ro) in enumerate(C):
        cid = f"r1-{i + 1:02d}"
        b.write(out / f"{cid}.wav", clips[cid])
        cands.append(dict(id=cid, file=f"{cid}.wav", kind=kind, note=note, reference_only=ro))
    b.write(out / "original.wav", ref)
    manifest = dict(window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS),
                    reference=dict(file="original.wav"), candidates=cands,
                    loudness=dict(rms=round(target, 5),
                                  method="equal RMS over the window, common gain to avoid clipping"),
                    note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    return manifest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--samgir", type=Path, default=b.MK2 / "scratch" / "samgir-agent")
    p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args()
    for c in build_round1(a.samgir, a.out)["candidates"]:
        print(c["id"], c["kind"], c["reference_only"], c["note"])


if __name__ == "__main__":
    main()
