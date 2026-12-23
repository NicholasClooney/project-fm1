"""Tests for t0_instrument_clips.py on synthetic noise (no game audio, no afconvert).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_t0_instrument*.py'
"""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t0_instrument_clips as clips

STEMS = ["drums", "bass", "other", "vocals", "guitar", "piano"]


class CutClips(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        rng = np.random.default_rng(1)
        noise = 0.1 * rng.standard_normal((29 * clips.BAR, 2))
        self.original = root / "original.wav"
        sf.write(self.original, noise, clips.SR)
        self.stems = root / "stems"
        self.stems.mkdir()
        for name in STEMS:
            sf.write(self.stems / f"{name}.wav", 0.01 * noise, clips.SR)
        self.out = root / "out"
        self.converted = []
        clips.main(self.original, self.stems, self.out, convert=lambda wav, m4a: self.converted.append((wav, m4a)))

    def read(self, name):
        return sf.read(self.out / f"{name}.wav")[0]

    def test_user_gets_one_wav_and_one_m4a_request_per_clip(self):
        names = [c[0] for c in clips.CLIPS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(sorted(p.stem for p in self.out.glob("*.wav")), sorted(names))
        self.assertEqual([m4a.stem for _, m4a in self.converted], names)

    def test_every_instrument_has_a_clip_of_the_original(self):
        for number in {c[0][:2] for c in clips.CLIPS}:
            self.assertTrue(any(c[0].startswith(number) and c[0].endswith("_original") for c in clips.CLIPS), number)

    def test_clip_spans_the_bars_it_names(self):
        self.assertEqual(len(self.read("01_flute_lead_original")), 4 * clips.BAR)
        self.assertEqual(len(self.read("10_held_c_chord_original")), round(0.6 * clips.BAR))

    def test_stem_clips_are_raised_and_original_clips_keep_their_level(self):
        self.assertAlmostEqual(np.abs(self.read("05_vocal_like_whoops_isolated")).max(), 10 ** (-3 / 20), places=3)
        original = sf.read(self.original)[0][4 * clips.BAR:8 * clips.BAR]
        np.testing.assert_allclose(self.read("01_flute_lead_original")[clips.FADE:-clips.FADE],
                                   original[clips.FADE:-clips.FADE], atol=1e-4)

    def test_band_limited_clip_drops_what_is_outside_the_band(self):
        low = self.read("04_low_drum_bass_bandlimited")[:, 0]
        spectrum = np.abs(np.fft.rfft(low))
        freqs = np.fft.rfftfreq(len(low), 1 / clips.SR)
        self.assertLess(spectrum[freqs > 1000].max(), 0.01 * spectrum[(freqs > 40) & (freqs < 150)].max())

    def test_hits_clip_holds_bar_1_plus_a_gap_after_each_hit(self):
        self.assertEqual(len(self.read("06_hand_drums_hits_one_by_one")), clips.BAR + 16 * int(0.35 * clips.SR))

    def test_index_lists_every_clip_in_markdown_and_html(self):
        md = (self.out / "index.md").read_text()
        page = (self.out / "index.html").read_text()
        for name, *_ in clips.CLIPS:
            self.assertIn(f"`{name}`", md)
            self.assertIn(f"src='{name}.m4a'", page)


if __name__ == "__main__":
    unittest.main()
