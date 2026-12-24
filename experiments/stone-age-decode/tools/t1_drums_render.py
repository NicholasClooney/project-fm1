"""Render t1's synthesized drum layer from the drum note list and the kit of FM1 voices.

    python -I tools/t1_drums_render.py <t1_drums.mid> <kit.json> <out.wav> [--only name,name] [--fm1-core folder]

Every drum sound is one FM1 (DX7) voice, played on the simulator one note at
a time and summed at its start. The MIDI file has one track per voice: the
track name is the voice, the velocity the loudness, the note length the time
the key is held (the low hand drum is cut by its next hit, like one drum
head). The kit gives each voice its file, pan and mixer gain. No game audio
goes in or comes out. See docs/research/t1-synth-drums.md.
"""
import argparse
import json
import sys
from pathlib import Path

import mido
import numpy as np
import soundfile as sf
from scipy.signal import butter, ellip, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_drums_lib as lib
import t1_drums_noise as noise

TAIL = 0.6  # seconds rendered after note off
KVS = 4  # key velocity sensitivity written on every carrier
# Every note passes this band: the original holds nothing above 11.025 kHz, and
# the voices were fitted inside it, so what they do outside it was never judged.
BAND = np.vstack([butter(2, 28, btype="high", fs=lib.SR, output="sos"),
                  ellip(8, 0.1, 60, 10600, btype="low", fs=lib.SR, output="sos")])  # 60 dB down from 11.5 kHz


def load_kit(path):
    """Kit dict with each voice's parameters loaded from its JSON file."""
    path = Path(path)
    kit = json.loads(path.read_text())
    for v in kit["voices"]:
        v["params"] = json.loads((path.parent / v["file"]).read_text())
    return kit


def voice_dict(p):
    """t1_drums_lib voice dict from stored search parameters."""
    return dict(alg=p["alg"], fb=p["fb"], ops=p["ops"],
                peg=[p["peg_r1"], p["peg_r2"], 99, 99, p["peg_l1"], 50, 50, p["peg_l4"]])


def read_notes(path):
    """Notes of a drum MIDI file: voice (track name), start sample, velocity, seconds held."""
    mid = mido.MidiFile(str(path))
    per_tick = lib.BAR / (4 * mid.ticks_per_beat)
    notes = []
    for track in mid.tracks:
        tick, held, name = 0, {}, None
        for msg in track:
            tick += msg.time
            if msg.type == "track_name":
                name = msg.name
            elif msg.type == "note_on" and msg.velocity > 0:
                held[msg.note] = (tick, msg.velocity)
            elif msg.type in ("note_off", "note_on") and msg.note in held:
                start, velocity = held.pop(msg.note)
                notes.append(dict(voice=name, tick=start, start=int(round(start * per_tick)), velocity=velocity,
                                  gate=(tick - start) * per_tick / lib.SR))
    return sorted(notes, key=lambda n: (n["start"], n["voice"]))


def write_notes(path, kit, notes):
    """One track per voice; notes carry tick, ticks (length) and velocity."""
    mid = mido.MidiFile(ticks_per_beat=lib.TICKS)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("track_name", name="t1 drums, synthesized", time=0))
    meta.append(mido.MetaMessage("set_tempo", tempo=int(round(60e6 / (60 * lib.SR * 4 / lib.BAR))), time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    mid.tracks.append(meta)
    for number, v in enumerate(kit["voices"]):
        mine = sorted((n for n in notes if n["voice"] == v["name"]), key=lambda n: n["tick"])
        if not mine:
            continue
        events = []
        for n, following in zip(mine, mine[1:] + [None]):
            end = n["tick"] + n["ticks"]
            if following is not None:  # one key per voice: it is up before it goes down again
                end = min(end, following["tick"])
            events.append((n["tick"], 1, n["velocity"]))
            events.append((end, 0, 0))
        events.sort()
        track, now = mido.MidiTrack(), 0
        track.append(mido.MetaMessage("track_name", name=v["name"], time=0))
        for tick, on, velocity in events:
            track.append(mido.Message("note_on" if on else "note_off", channel=number % 16, note=v["params"]["note"],
                                      velocity=velocity, time=tick - now))
            now = tick
        mid.tracks.append(track)
    mid.save(str(path))


def velocity_curve(emu):
    """dB of every velocity 1..127 against velocity 100, for carriers with KVS as rendered."""
    probe = dict(alg=32, fb=0, ops=[dict(lib.OP_OFF, ol=99)] + [dict(lib.OP_OFF) for _ in range(5)])
    voice = lib.voice_bytes(probe, kvs=KVS)
    peak = [np.abs(lib.play(emu, voice, 60, v, 0.1, 0.1)[2000:4000]).max() for v in range(1, 128)]
    return 20 * np.log10(np.array(peak) / peak[99])


class Player:
    """Plays kit voices on the simulator and caches each distinct note."""

    def __init__(self, emu, kit):
        self.emu, self.cache = emu, {}
        self.voices = {v["name"]: v for v in kit["voices"]}
        self.bytes = {n: lib.voice_bytes(voice_dict(v["params"]), name=n.upper(), kvs=KVS)
                      for n, v in self.voices.items() if v["params"].get("type") != "noise"}
        self.curve = None

    def note(self, name, velocity, gate):
        """Mono samples of one note at mixer gain, starting at the note on."""
        gate = round(gate, 4)
        key = (name, velocity, gate)
        if key not in self.cache:
            v = self.voices[name]
            if v["params"].get("type") == "noise":  # the code synth follows the FM voices' velocity curve
                if self.curve is None:
                    self.curve = velocity_curve(self.emu)
                x = noise.note(v["params"], float(self.curve[velocity - 1]))
            else:
                x = lib.play(self.emu, self.bytes[name], v["params"]["note"], velocity, gate + TAIL, gate)
            x = sosfilt(BAND, x)
            self.cache[key] = x * 10 ** (v.get("gain_db", 0.0) / 20)
        return self.cache[key]

    def offset(self, name):
        """Samples a voice is placed after its grid position (found by the search)."""
        return 16 * self.voices[name]["params"].get("shift", 0)

    def delay(self, name):
        """Samples a voice is struck after the step (strokes of a roll); written into the note's tick."""
        return int(round(self.voices[name].get("delay", 0.0) * lib.SR))

    def layer(self, notes, length, only=None):
        """Stereo drum layer. Pan is (L-R)/(L+R); the mono sum keeps the voice's level."""
        out = np.zeros((length, 2))
        for n in notes:
            if only and n["voice"] not in only:
                continue
            x = self.note(n["voice"], n["velocity"], n["gate"])
            start = n["start"] + self.offset(n["voice"])
            if start < 0:
                x, start = x[-start:], 0
            end = min(length, start + len(x))
            if end <= start:
                continue
            pan = self.voices[n["voice"]].get("pan", 0.0)
            out[start:end, 0] += x[:end - start] * (1 + pan)
            out[start:end, 1] += x[:end - start] * (1 - pan)
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mid")
    ap.add_argument("kit")
    ap.add_argument("out")
    ap.add_argument("--only")
    ap.add_argument("--fm1-core")
    a = ap.parse_args()
    kit = load_kit(a.kit)
    player = Player(lib.load_emu(a.fm1_core), kit)
    notes = read_notes(a.mid)
    layer = player.layer(notes, lib.BARS * lib.BAR + lib.SR, set(a.only.split(",")) if a.only else None)
    peak = float(np.abs(layer).max())
    print(len(notes), "notes, peak", round(peak, 3))
    sf.write(a.out, layer, lib.SR, subtype="PCM_16")


if __name__ == "__main__":
    main()
