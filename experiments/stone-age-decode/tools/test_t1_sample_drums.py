"""Tests for t1_sample_drums.py with made-up samples (no SoundFont and no game audio needed).

    scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_t1_sample*.py'
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_sample_drums as drums

SR = drums.SR


def ping(freq, seconds=0.4, decay=0.08):
    t = np.arange(int(seconds * SR)) / SR
    return np.sin(2 * np.pi * freq * t) * np.exp(-t / decay)


class FakeKit(drums.Kit):
    """A kit whose samples are decaying sines instead of bank samples."""

    TONES = {"thud": 100.0, "tick": 3000.0}

    def sample(self, bank_name, name):
        key = (bank_name, name)
        if key not in self._samples:
            self._samples[key] = drums.Sample(name, ping(self.TONES[name]), SR)
        return self._samples[key]


def fake_kit(folder, **extra):
    voices = [dict(name="low", bank="fake", sample="thud", shift_st=0.0, gain_db=-12.0, pan=-0.5),
              dict(name="hat", bank="fake", sample="tick", shift_st=0.0, gain_db=-20.0, pan=0.0, **extra)]
    path = Path(folder) / "kit.json"
    path.write_text(json.dumps(dict(banks={}, voices=voices)))
    return FakeKit(path)


class Timing(unittest.TestCase):
    def test_off_sixteenths_are_swung(self):
        self.assertEqual(drums.step_pos(0), 0)
        self.assertEqual(drums.step_pos(1), drums.SWING)
        self.assertEqual(drums.step_pos(2), drums.EIGHTH)
        self.assertEqual(drums.hit_pos(2, 3), drums.BAR + drums.EIGHTH + drums.SWING)


class Playing(unittest.TestCase):
    def test_an_octave_up_doubles_the_pitch(self):
        s = drums.Sample("a", ping(200.0, decay=10.0), SR)
        x = s.play(12.0, 8192)[:4096]
        peak = np.argmax(np.abs(np.fft.rfft(x * np.hanning(len(x))))) * SR / len(x)
        self.assertAlmostEqual(peak, 400.0, delta=12.0)

    def test_a_glide_ends_at_its_target_pitch(self):
        s = drums.Sample("a", ping(200.0, seconds=1.0, decay=10.0), SR)
        x = s.play(0.0, 16384, (0.0, 12.0, 0.1))[-4096:]
        peak = np.argmax(np.abs(np.fft.rfft(x * np.hanning(len(x))))) * SR / len(x)
        self.assertAlmostEqual(peak, 400.0, delta=12.0)

    def test_a_held_note_is_cut_and_fades_to_silence(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = fake_kit(folder)
            x = kit.note("low", 0.0, hold=0.1)
            self.assertEqual(len(x), int((0.1 + drums.FADE) * SR))
            self.assertAlmostEqual(float(abs(x[-1])), 0.0, places=6)

    def test_the_mono_sum_keeps_a_panned_voice_at_its_level(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = fake_kit(folder)
            layer = kit.layer([dict(bar=1, step=0, voice="low", level_db=0.0)], drums.BAR)
            x = kit.note("low", 0.0)
            np.testing.assert_allclose(layer.mean(axis=1)[:len(x)], x)
            left, right = np.abs(layer[:, 0]).max(), np.abs(layer[:, 1]).max()
            self.assertAlmostEqual((left - right) / (left + right), -0.5)  # pan is (L-R)/(L+R)


class Levels(unittest.TestCase):
    def pattern(self):
        return [dict(bar=bar, step=step, voice=voice)
                for bar in (1, 2, 3, 4) for step, voice in ((0, "low"), (0, "hat"), (4, "hat"), (8, "low"), (12, "hat"))]

    def test_the_fit_finds_the_levels_a_layer_was_made_with(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = fake_kit(folder)
            made = [dict(n, level_db=-6.0 if n["voice"] == "low" else 3.0) for n in self.pattern()]
            target = kit.layer(made, 4 * drums.BAR).mean(axis=1)
            found = drums.fit_levels(kit, self.pattern(), target)
            self.assertEqual(len(found), len(made))
            for want, got in zip(made, sorted(found, key=lambda n: (n["bar"], n["step"], n["voice"] != "low"))):
                self.assertAlmostEqual(got["level_db"], want["level_db"], delta=1.01)

    def test_a_note_the_target_does_not_hold_is_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = fake_kit(folder)
            made = [dict(n, level_db=0.0) for n in self.pattern() if n["voice"] == "low"]
            target = kit.layer(made, 4 * drums.BAR).mean(axis=1)
            found = drums.fit_levels(kit, self.pattern(), target)
            self.assertEqual({n["voice"] for n in found}, {"low"})

    def test_no_note_peaks_above_the_target(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = fake_kit(folder)
            made = [dict(n, level_db=0.0) for n in self.pattern()]
            target = kit.layer(made, 4 * drums.BAR).mean(axis=1)
            kit.voices["hat"]["decay"] = 0.002  # a much shorter hat would need a far higher peak
            kit._notes.clear()
            for n in drums.fit_levels(kit, self.pattern(), target):
                a = drums.hit_pos(n["bar"], n["step"])
                top = drums.PEAK_ROOM * np.abs(target[a:a + drums.SWING]).max()
                self.assertLessEqual(np.abs(kit.note(n["voice"], n["level_db"])).max(), top * 1.06)

    def test_a_step_that_peaks_too_high_is_turned_down(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = fake_kit(folder)
            made = [dict(bar=1, step=0, voice="low", level_db=0.0), dict(bar=1, step=4, voice="hat", level_db=0.0)]
            target = kit.layer(made, drums.BAR)
            loud = [dict(made[0], level_db=6.0), dict(made[1])]
            tamed = {n["voice"]: n["level_db"] for n in drums.tame_peaks(kit, loud, target)}
            self.assertLessEqual(tamed["low"], 1.0)
            self.assertGreaterEqual(tamed["low"], 0.0)
            self.assertEqual(tamed["hat"], 0.0)

    def test_a_fixed_level_voice_keeps_its_level(self):
        with tempfile.TemporaryDirectory() as folder:
            kit = fake_kit(folder, fixed_level=True)
            made = [dict(n, level_db=-9.0) for n in self.pattern()]
            target = kit.layer(made, 4 * drums.BAR).mean(axis=1)
            found = drums.fit_levels(kit, self.pattern(), target)
            self.assertEqual({n["level_db"] for n in found if n["voice"] == "hat"}, {0.0})

    def test_a_loop_takes_the_median_and_drops_rare_notes(self):
        notes = [dict(bar=bar, step=0, voice="low", level_db=db)
                 for bar, db in ((5, -3.0), (7, -1.0), (9, -2.0), (11, -2.0), (6, 0.0), (8, 2.0), (10, 1.0), (12, 1.0))]
        notes += [dict(bar=bar, step=4, voice="hat", level_db=0.0) for bar in (5, 7, 9)]
        notes += [dict(bar=6, step=6, voice="hat", level_db=0.0)]  # in one of the four even bars only
        out = drums.loop_levels(notes, bars=range(5, 13))
        low = {n["bar"]: n["level_db"] for n in out if n["voice"] == "low"}
        self.assertEqual({low[5], low[7], low[9], low[11]}, {-2.0})  # odd and even bars keep their own levels
        self.assertEqual({low[6], low[8], low[10], low[12]}, {1.0})
        self.assertEqual(sorted((n["bar"], n["step"]) for n in out if n["voice"] == "hat"), [(5, 4), (7, 4), (9, 4)])


if __name__ == "__main__":
    unittest.main()
