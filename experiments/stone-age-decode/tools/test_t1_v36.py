"""Tests for t1_v36.py: the slide notes and the MIDI rewrite (no audio or handover file needed).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_t1_v36.py'
"""
import sys
import unittest
from pathlib import Path

import mido
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_v36 as v36

TABLE = dict(h=[0, -6], dec=[8, 6], att=0.004)


def midi(bass, low, other=()):
    """A small file in v3.5's shape. Notes are (start tick, length ticks, pitch, velocity)."""
    mid = mido.MidiFile(ticks_per_beat=480)
    for name, channel, notes in (("Low keyboard note", 8, low), ("Bass (Synth Bass 1)", 0, bass), ("Melody 1", 1, other)):
        events = [(0, mido.MetaMessage("track_name", name=name))]
        for start, length, pitch, velocity in notes:
            events.append((start, mido.Message("note_on", channel=channel, note=pitch, velocity=velocity)))
            events.append((start + length, mido.Message("note_off", channel=channel, note=pitch)))
        events.append((max(t for t, _ in events), mido.MetaMessage("end_of_track")))
        mid.tracks.append(v36.to_track(events))
    return mid


class SlideNote(unittest.TestCase):
    def test_low_e_starts_four_semitones_flat_and_settles(self):
        self.assertAlmostEqual(float(v36.slide_semitones(40, 0.0)), -4.0)
        self.assertAlmostEqual(float(v36.slide_semitones(40, 0.07)), -4.0 / np.e)
        self.assertLess(abs(float(v36.slide_semitones(40, 0.4))), 0.05)

    def test_low_g_slides_in_a_straight_line_and_arrives_after_210_ms(self):
        self.assertAlmostEqual(float(v36.slide_semitones(43, 0.0)), -6.5)
        self.assertAlmostEqual(float(v36.slide_semitones(43, 0.105)), -3.25)
        self.assertEqual(float(v36.slide_semitones(43, 0.21)), 0.0)
        self.assertEqual(float(v36.slide_semitones(43, 0.4)), 0.0)

    def test_settled_note_sounds_at_the_written_pitch_with_the_table_s_overtones(self):
        x = v36.slide_note(43, 1.0, TABLE, 0.012)
        seg = x[int(0.4 * v36.SR):int(0.9 * v36.SR)]
        spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
        hz = np.fft.rfftfreq(len(seg), 1 / v36.SR)
        self.assertAlmostEqual(hz[spec.argmax()], 98.0, delta=2.0)
        second = spec[np.abs(hz - 196.0).argmin()] / spec.max()
        self.assertAlmostEqual(20 * np.log10(second), -6 + (6 - 8) * -0.65, delta=1.0)  # -6 dB, fading 2 dB/s slower

    def test_note_fades_out_after_its_end(self):
        x = v36.slide_note(40, 0.2, TABLE, 0.012)
        self.assertLess(np.abs(x[int(0.3 * v36.SR):]).max(), 1e-3 * np.abs(x).max())


class OneLowPart(unittest.TestCase):
    def setUp(self):
        # bar 1: low E on the bass, short low D on the keys. bar 2: low G 60 ticks late, a mid-bar low G on the keys.
        self.old = midi(bass=[(0, 376, 40, 112), (1980, 324, 43, 100)],
                        low=[(384, 115, 38, 100), (2640, 400, 43, 100)], other=[(0, 100, 74, 90)])
        self.new, self.moved = v36.one_low_part(self.old)

    def test_bass_track_is_gone_and_its_notes_are_on_the_low_part(self):
        self.assertEqual(len(self.new.tracks), 2)
        low = [n for n in v36.read_notes(self.new) if n["ch"] == 8]
        self.assertEqual([(n["tick"], n["n"], n["v"]) for n in low],
                         [(0, 40, 100), (384, 38, 100), (1920, 43, 100), (2640, 43, 100)])
        self.assertFalse([n for n in v36.read_notes(self.new) if n["ch"] == 0])

    def test_low_g_moves_to_the_bar_start_and_keeps_its_end(self):
        g = next(n for n in v36.read_notes(self.new) if n["tick"] == 1920)
        self.assertAlmostEqual(g["d"], 384 * v36.BAR / 1920 / v36.SR)
        self.assertEqual(self.moved[(0, 1980, 43)], (8, 1920, 43))

    def test_only_the_bar_start_notes_slide(self):
        low = [n for n in v36.read_notes(self.new) if n["ch"] == 8]
        self.assertEqual([v36.is_slide_note(n["ch"], n["n"], n["tick"]) for n in low], [True, False, True, False])

    def test_pitch_bend_draws_the_slide_and_is_back_at_zero_before_the_next_note(self):
        events = v36.absolute(self.new.tracks[0])
        ccs = [(m.control, m.value) for _, m in events if m.type == "control_change"]
        self.assertEqual(ccs, [(101, 0), (100, 0), (6, 12), (38, 0)])
        bends = [(t, m.pitch) for t, m in events if m.type == "pitchwheel"]
        self.assertEqual(bends[0], (0, round(-4 / 12 * 8192)))
        at = dict(bends)
        self.assertEqual(at[1920], round(-6.5 / 12 * 8192))
        last_before_d = max(t for t, _ in bends if t <= 384)
        self.assertEqual(at[last_before_d], 0)
        self.assertEqual(bends[-1][1], 0)
        self.assertLessEqual(bends[-1][0], 1920 + 384)
        # the bend is set before its note starts
        order = [m.type for t, m in events if t == 1920]
        self.assertLess(order.index("pitchwheel"), order.index("note_on"))

    def test_other_tracks_are_untouched(self):
        self.assertEqual(list(self.new.tracks[1]), list(self.old.tracks[2]))

    def test_a_bass_note_v35_did_not_play_on_the_fm1_voice_is_refused(self):
        with self.assertRaises(ValueError):
            v36.one_low_part(midi(bass=[(0, 376, 40, 112), (960, 100, 38, 100)], low=[(384, 115, 38, 100)]))


class Settings(unittest.TestCase):
    def test_each_kept_note_keeps_its_loudness_and_moved_notes_get_the_fitted_level(self):
        old = midi(bass=[(0, 376, 40, 112), (1980, 324, 43, 100)],
                   low=[(384, 115, 38, 100), (2640, 400, 43, 100)], other=[(0, 100, 74, 90)])
        new, moved = v36.one_low_part(old)
        # v3.5 order: (0, bass E), (0, melody), (384, D), (1980, bass G), (2640, G)
        fit = v36.settings(dict(P={"key_gain": 0.5}, gains=[9.0, 0.3, 0.4, 9.0, 0.5]), old, new, moved)
        # v3.6 order: (0, melody), (0, low E), (384, D), (1920, low G), (2640, G)
        self.assertEqual(fit["gains"], [0.3, v36.LEVELS[40], 0.4, v36.LEVELS[43], 0.5])
        self.assertEqual(fit["P"], {"key_gain": 0.5})

    def test_slide_line_places_each_note_at_its_start_with_its_level(self):
        old = midi(bass=[(0, 376, 40, 112)], low=[(384, 115, 38, 100)])
        new, _ = v36.one_low_part(old)
        notes = v36.read_notes(new)
        P = dict(key_tab={"38": TABLE}, key_rel_short=0.012, key_gain=0.5)
        line = v36.slide_line(notes, [2.0, 7.0], P, v36.SR)
        unit = v36.slide_note(40, notes[0]["d"], TABLE, 0.012)
        np.testing.assert_allclose(line[:len(unit)], unit * 0.5 * 2.0)

    def test_delivered_velocities_follow_the_loudness_list(self):
        old = midi(bass=[(0, 376, 40, 112)], low=[(384, 115, 38, 100)], other=[(0, 100, 74, 90)])
        new, _ = v36.one_low_part(old)
        _, velocity = v36.with_velocities(new, [1.0, 2.0, 1.0])
        self.assertEqual(velocity[(8, 0, 40)], 90)  # 100 * 2.0 * 0.45
        self.assertEqual(velocity[(8, 384, 38)], 45)
        self.assertEqual(velocity[(1, 0, 74)], round(90 * (10 ** (-3 / 20)) ** (1 / 1.5)))


class Limiter(unittest.TestCase):
    def test_mix_under_full_scale_is_left_alone_and_a_louder_one_is_limited(self):
        quiet = np.full((v36.BARS * v36.BAR + v36.SR, 2), 0.9)
        out, peak = v36.finish(quiet.copy(), 0.0)
        self.assertEqual(peak, 0.9)
        self.assertEqual(out[1000, 0], 0.9)
        out, peak = v36.finish(quiet.copy() * 1.2, 0.0)
        self.assertGreater(peak, 0.999)
        self.assertLess(out.max(), 0.999)
        out, peak = v36.finish(quiet.copy() * 1.2, -2.0)
        self.assertLess(peak, 0.999)


if __name__ == "__main__":
    unittest.main()
