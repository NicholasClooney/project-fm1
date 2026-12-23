"""Tests for t1_bass_from_syx.py with a stand-in simulator (no voice file, MIDI or audio needed).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_t1_bass*.py'
"""
import sys
import tempfile
import unittest
from pathlib import Path

import mido
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_bass_from_syx as bass


class FakeEmu:
    """Returns a constant 1.0 for every note and records what it was asked to play."""

    def __init__(self):
        self.calls = []

    def render(self, parts, seconds):
        self.calls.append((parts[0]["voice"], parts[0]["events"], seconds))
        return np.ones((int(round(seconds * bass.SR)), 2), dtype=np.float32)


def write_mid(path, notes):
    """notes: (channel, start tick, length ticks, pitch), 480 ticks per beat."""
    mid = mido.MidiFile(ticks_per_beat=480)
    for channel in sorted({n[0] for n in notes}):
        track, now = mido.MidiTrack(), 0
        for _, start, length, pitch in sorted(n for n in notes if n[0] == channel):
            track.append(mido.Message("note_on", channel=channel, note=pitch, velocity=90, time=start - now))
            track.append(mido.Message("note_off", channel=channel, note=pitch, time=length))
            now = start + length
        mid.tracks.append(track)
    mid.save(path)


class BassFromSyx(unittest.TestCase):
    def render(self, notes, gains, gain_db=0.0):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "t.mid")
            write_mid(path, notes)
            emu = FakeEmu()
            out, count = bass.render_bass(emu, b"voice", bass.read_notes(path), gains, gain_db)
        return emu, out, count

    def test_plays_only_the_bar_start_bass_notes(self):
        # low E anywhere, low G at a bar start: played. Low G mid bar, low D, another part: not.
        notes = [(0, 0, 480, 40), (0, 1920, 480, 43), (0, 2880, 240, 43), (0, 3840, 240, 38), (8, 0, 480, 40)]
        emu, _, count = self.render(notes, [1.0] * 5)
        self.assertEqual(count, 2)
        self.assertEqual([c[1][0][2] for c in emu.calls], [40, 43])

    def test_each_note_sits_at_its_start_with_its_own_loudness_and_the_fixed_gain(self):
        # sorted by start, then part: (0, E), (8, E), (0, G at bar 2)
        notes = [(0, 0, 480, 40), (8, 0, 480, 40), (0, 1920, 480, 43)]
        _, out, _ = self.render(notes, [0.5, 9.0, 0.25], gain_db=20.0)
        self.assertAlmostEqual(out[10], 5.0)
        self.assertAlmostEqual(out[bass.BAR + 10], 2.5)
        self.assertEqual(out[bass.BAR - 10], 0.0)  # first note and its tail are over

    def test_note_is_held_for_its_length_then_released(self):
        emu, _, _ = self.render([(0, 0, 960, 40)], [1.0])
        _, events, seconds = emu.calls[0]
        held = 960 * bass.BAR / 1920 / bass.SR
        self.assertEqual(events[0], (0.0, "on", 40, bass.VELOCITY))
        self.assertAlmostEqual(events[1][0], held)
        self.assertAlmostEqual(seconds, held + bass.TAIL)

    def test_fit_that_does_not_match_the_midi_is_refused(self):
        with self.assertRaises(ValueError):
            self.render([(0, 0, 480, 40)], [1.0, 1.0])


if __name__ == "__main__":
    unittest.main()
