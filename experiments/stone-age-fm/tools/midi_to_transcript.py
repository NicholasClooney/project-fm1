"""Convert part A transcript MIDI (bass, other, vocals, drums tracks) to the JSON used by analyze_composition.py.

Usage: python tools/midi_to_transcript.py MIDI_DIR OUT_DIR TRACK [TRACK...]
MIDI_DIR/<track>/<track>.mid -> OUT_DIR/<track>/{bass,other,vocals,drums}.json
"""
import json
import sys
from pathlib import Path

import mido

DRUM_KIND = {35: "kick", 36: "kick", 38: "snare", 40: "snare", 42: "hat", 44: "hat", 46: "hat"}


def convert(path, dest):
    midi = mido.MidiFile(path)
    dest.mkdir(parents=True, exist_ok=True)
    for track in midi.tracks:
        name = track.name
        if name not in ("bass", "other", "vocals", "drums"):
            continue
        now, open_notes, out = 0.0, {}, []
        for msg in track:
            now += mido.tick2second(msg.time, midi.ticks_per_beat, 500000)
            if msg.type == "note_on" and msg.velocity:
                open_notes[msg.note] = (now, msg.velocity)
            elif msg.type in ("note_off", "note_on") and msg.note in open_notes:
                start, vel = open_notes.pop(msg.note)
                if name == "drums":
                    out.append([round(start, 4), DRUM_KIND.get(msg.note, "hat"), round(vel / 127, 3)])
                else:
                    out.append([round(start, 4), round(now, 4), msg.note, round(vel / 127, 3)])
        (dest / f"{name}.json").write_text(json.dumps(sorted(out)))


if __name__ == "__main__":
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    for t in sys.argv[3:]:
        convert(src / t / f"{t}.mid", out / t)
