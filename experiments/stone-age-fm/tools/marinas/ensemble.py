"""Render a composed multi-part MIDI as a full piece with the current best Marinas-lab presets.

    nice -n 19 ../../scratch/marinas-lab/venv/bin/python -m tools.marinas.ensemble IN.mid OUT.wav \
        [--library ../../scratch/marinas-lab/now/work/library.json] [--lead lead-voice-c2] [--seconds 85]

Parts (from the M21 composer's track names) map to presets: lead -> lead-voice, accompaniment -> other-sustain
(long notes) and other-pluck (short notes), bass -> bass-sub + bass-synth, percussion -> drums-tonal (kick, snare
body) + drums-noisy (snare, hats). Notes outside an instrument's range fold by octaves. Each stem is loudness
matched, then mixed with fixed weights and peak normalised. Renders use score + params + seed only.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from .events import Note, Score
from .params import TimbreParams
from .render import Renderer, SR

RANGE = {"bass": (31, 55), "drum": (40, 70), "woodblock": (55, 90), "tone": (48, 76), "flute": (60, 84)}
VEL = {"flute": 1.0}                 # fitted non-flute presets are quiet-scored, as in the lab demos
BASE_VEL = 0.26
# stem -> (instrument, preset, mix weight)
STEMS = {
    "lead": ("flute", "lead-voice-c2", 1.0),
    "sustain": ("flute", "other-sustain-c2", 0.55),
    "pluck": ("tone", "other-pluck-c0", 0.6),
    "bass-sub": ("bass", "bass-sub-c1", 0.9),
    "bass-synth": ("bass", "bass-synth-c2", 0.45),
    "kick": ("drum", "drums-tonal-c2", 0.8),
    "perc": ("woodblock", "drums-noisy-c0", 0.5),
}


def fold(pitch, inst):
    lo, hi = RANGE[inst]
    while pitch < lo: pitch += 12
    while pitch > hi: pitch -= 12
    return pitch


def read_notes(events, names):
    """(channel, role, pitch, t0, dur, vel01) from perform.parse events."""
    open_, out = {}, []
    for ms, (st, n, v) in events:
        ch, t = st & 15, ms / 1000
        if st & 0xF0 == 0x90 and v:
            open_[(ch, n)] = (t, v)
        elif st & 0xF0 in (0x80, 0x90) and (ch, n) in open_:
            t0, v0 = open_.pop((ch, n))
            out.append((ch, "percussion" if ch == 9 else names.get(ch, "?"), n, t0, max(t - t0, 0.05), v0 / 127))
    return out


def stem_scores(notes, seconds):
    sc = {k: [] for k in STEMS}
    for ch, role, p, t0, d, v in notes:
        if t0 >= seconds:
            continue
        def add(stem, pitch, dur, vel):
            inst = STEMS[stem][0]
            sc[stem].append(Note(inst, float(fold(pitch, inst)), t0, dur, vel * VEL.get(inst, BASE_VEL)))
        if role == "lead":
            add("lead", p, d, v)
        elif role == "accompaniment":
            add("sustain" if d >= 0.6 else "pluck", p, d, v)
        elif role == "bass":
            add("bass-sub", p, d, v); add("bass-synth", p, d, v)
        elif role == "percussion":
            if p in (35, 36): add("kick", 42, 0.3, v)
            elif p in (38, 40): add("kick", 58, 0.2, v * .6); add("perc", 72, 0.15, v)
            else: add("perc", 88, 0.08, v * (0.6 if p in (42, 44) else 0.9))
    return {k: Score(tuple(v), seconds + 2.0) for k, v in sc.items() if v}


def active_rms(x):
    w = x[np.abs(x) > 1e-4 * max(np.abs(x).max(), 1e-9)]
    return float(np.sqrt(np.mean(w ** 2))) if len(w) else 0.0


def build(mid, library, seconds=85.0, lead="lead-voice-c2", seed=98, loop=True, log=print):
    sys.path.insert(0, ".")
    import perform
    events, names = perform.parse(Path(mid).read_bytes())
    notes = read_notes(events, names)
    length = max(t0 + d for _, _, _, t0, d, _ in notes)
    if loop and length < seconds:        # play the piece again to reach the target length
        notes = notes + [(c, r, p, t0 + length + .5, d, v) for c, r, p, t0, d, v in notes]
    lib = json.loads(Path(library).read_text())
    presets = {p["name"]: p for v in lib.values() if v.get("status") == "ok" for p in v["presets"]}
    stems = dict(STEMS); stems["lead"] = ("flute", lead, 1.0)
    globals()["STEMS"].update(stems)
    r, n = Renderer(), round((seconds + 2.0) * SR)
    mix = np.zeros(n)
    for stem, score in stem_scores(notes, seconds).items():
        inst, name, w = STEMS[stem]
        p = presets[name]
        y = r.render(score, TimbreParams(p["values"], p["gains"]), None, seed)[:n]
        g = min(0.1 / max(active_rms(y), 1e-9), 4.0)   # cap: sparse hits would otherwise be boosted harshly
        log(f"{stem}: {len(score.notes)} notes, {name}, gain {g:.2f}")
        mix[:len(y)] += y * g * w
    out = mix[: round(seconds * SR)]
    fade = round(3.0 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out * (0.89 / max(np.abs(out).max(), 1e-9))     # about -1 dBFS peak


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mid"); ap.add_argument("out")
    ap.add_argument("--library", default="scratch/marinas-lab/now/work/library.json")
    ap.add_argument("--lead", default="lead-voice-c2")
    ap.add_argument("--seconds", type=float, default=85.0)
    a = ap.parse_args()
    y = build(a.mid, a.library, a.seconds, a.lead)
    wavfile.write(a.out, SR, (y * 32767).astype(np.int16))
