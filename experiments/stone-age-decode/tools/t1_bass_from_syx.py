"""Render t1's FM1 bass (the bar-start scoop notes of v3.5) straight from a voice file.

    python -I tools/t1_bass_from_syx.py <voice.syx|.vced> <t1_notes13.mid> <v35.json> <out.wav>
                                        [--gain-db 18.2] [--fm1-core ../../lib/fm1-core]

Replaces handover/scripts/fmbass_render.py for v3.5. That script scaled the
bass to the loudness of an earlier render's bass stem, which was not handed
over. Here the level is the fixed GAIN_DB below, so the only inputs are the
voice file, the MIDI file and the committed fit (one loudness value per note).
The slide into pitch comes from the voice's own DX7 pitch envelope; no pitch
bend is sent. See docs/research/t1-bass-from-syx.md.
"""
import argparse
import json
import sys
from pathlib import Path

import mido
import numpy as np
import soundfile as sf

SR = 44100
BAR = 105808  # samples per bar of t1 (100.03 BPM)
BARS = 28
CHANNELS = (0, 1, 2, 3, 8)  # the parts the fit's loudness list covers, in order
VELOCITY = 100
TAIL = 0.4  # seconds rendered after note off
# The level fmbass_render.py got from the missing reference stem, recovered by
# least squares from the v3.5 bass it wrote (residual 63 dB below the signal).
GAIN_DB = 18.2007


def read_notes(path):
    """Every note the fit covers, in the order of the fit's loudness list."""
    mid = mido.MidiFile(path)
    samples_per_tick = BAR / (4 * mid.ticks_per_beat)
    notes = []
    for track in mid.tracks:
        tick, held = 0, {}
        for msg in track:
            tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                held[(msg.channel, msg.note)] = tick
            elif msg.type in ("note_off", "note_on") and (msg.channel, msg.note) in held:
                start = held.pop((msg.channel, msg.note))
                if msg.channel in CHANNELS:
                    notes.append(dict(channel=msg.channel, tick=start, note=msg.note,
                                      start=int(round(start * samples_per_tick)),
                                      seconds=(tick - start) * samples_per_tick / SR))
    return sorted(notes, key=lambda n: (n["start"], n["channel"], n["note"]))


def is_bar_start_bass(note):
    """The notes v3.5 leaves on the FM1 voice: low E, and low G at a bar start."""
    return note["channel"] == 0 and (
        note["note"] == 40 or (note["note"] == 43 and note["tick"] % 1920 < 200))


def render_bass(emu, voice, notes, gains, gain_db=GAIN_DB):
    """Mono bass line, one simulator render per note, summed at its start."""
    if len(gains) != len(notes):
        raise ValueError(f"fit has {len(gains)} loudness values, MIDI has {len(notes)} notes")
    out = np.zeros(BARS * BAR + SR)
    count = 0
    for note, gain in zip(notes, gains):
        if not is_bar_start_bass(note):
            continue
        events = [(0.0, "on", note["note"], VELOCITY), (note["seconds"], "off", note["note"], 0)]
        y = emu.render([dict(voice=voice, channel=0, events=events)],
                       note["seconds"] + TAIL)[:, 0].astype(float)
        end = min(len(out), note["start"] + len(y))
        out[note["start"]:end] += gain * y[:end - note["start"]]
        count += 1
    return out * 10 ** (gain_db / 20), count


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("voice"), ap.add_argument("mid"), ap.add_argument("fit"), ap.add_argument("out")
    ap.add_argument("--gain-db", type=float, default=GAIN_DB)
    ap.add_argument("--fm1-core", default=str(here.parent.parent.parent / "lib" / "fm1-core"))
    a = ap.parse_args()
    sys.path.insert(0, a.fm1_core)
    import emu

    voice = emu.load_voice(a.voice)
    gains = json.load(open(a.fit))["gains"]
    x, count = render_bass(emu, voice, read_notes(a.mid), gains, a.gain_db)
    sf.write(a.out, np.stack([x, x], 1), SR, subtype="PCM_16")
    print(f"{count} notes, gain {a.gain_db:.2f} dB, peak {np.abs(x).max():.3f}, "
          f"rms {20 * np.log10(np.sqrt((x ** 2).mean())):.2f} dBFS -> {a.out}")


if __name__ == "__main__":
    main()
