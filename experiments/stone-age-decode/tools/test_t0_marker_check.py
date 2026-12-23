"""Tests for t0_marker_check.py on synthetic noise (no game audio, no afconvert).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_t0_marker*.py'
"""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t0_marker_check as check


class CutSnippets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        noise = 0.1 * np.random.default_rng(1).standard_normal((int(29 * check.BAR * check.SR), 2))
        self.original = root / "original.wav"
        sf.write(self.original, noise, check.SR)
        self.stems = root / "stems"
        self.stems.mkdir()
        for name in check.ALL_STEMS:
            sf.write(self.stems / f"{name}.wav", 0.01 * noise, check.SR)
        self.out = root / "out"
        self.converted = []
        check.main(self.original, self.stems, self.out, convert=lambda wav, m4a: self.converted.append(m4a.name))

    def test_user_gets_one_snippet_per_row_named_by_its_timestamp(self):
        self.assertEqual(len(self.converted), len(check.SNIPPETS))
        self.assertEqual(len(set(self.converted)), len(self.converted))
        self.assertIn("0m05.2s_shaker_entry.m4a", self.converted)
        self.assertIn("0m49.0s_vocal_rough_fm_sketch_alone.m4a", self.converted)

    def test_index_lists_every_snippet_with_its_bar_and_question(self):
        index = (self.out / "index.md").read_text()
        for name in self.converted:
            self.assertIn(name, index)
        self.assertIn("| 0m05.2s | bar 3, beat 1.5 | marker 3 |", index)

    def test_snippet_runs_from_a_second_before_to_seconds_after(self):
        for event, slug, start, end, *_ in check.SNIPPETS:
            self.assertLessEqual(start, event - 0.9, slug)
            self.assertLessEqual(end - start, 6.01, slug)
            data, _ = sf.read(self.out / f"{check.stamp(event)}_{slug}.wav")
            self.assertEqual(len(data), int(round(end * check.SR)) - int(round(start * check.SR)), slug)


class WhoopSketch(unittest.TestCase):
    def test_call_glides_up_to_its_peak_and_back(self):
        tone = check.whoop(0.3, 760, 940, 800, 0.5, -20)
        self.assertEqual(len(tone), int(round(0.3 * check.SR)))
        self.assertAlmostEqual(tone[0], 0.0, places=6)
        self.assertLessEqual(np.abs(tone).max(), 0.1 + 1e-9)

        def pitch(part):
            spectrum = np.abs(np.fft.rfft(part * np.hanning(len(part)), 1 << 16))
            return spectrum.argmax() * check.SR / (1 << 16)

        third = len(tone) // 3
        self.assertGreater(pitch(tone[third:2 * third]), pitch(tone[:third]) + 40)
        self.assertGreater(pitch(tone[third:2 * third]), pitch(tone[2 * third:]) + 40)

    def test_calls_play_only_in_bars_21_to_28(self):
        track = check.whoop_track(29 * check.BAR)
        first, last = int(20 * check.BAR * check.SR), int(28 * check.BAR * check.SR)
        self.assertEqual(np.abs(track[:first]).max(), 0.0)
        self.assertEqual(np.abs(track[last + int(0.3 * check.SR):]).max(), 0.0)
        self.assertGreater(np.abs(track[first:last]).max(), 0.01)


if __name__ == "__main__":
    unittest.main()
