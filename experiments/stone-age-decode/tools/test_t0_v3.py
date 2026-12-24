"""Tests for the t0 v3 build on synthetic noise (no game audio, no afconvert, no ffmpeg).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_t0_v3*.py'
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t0_v3 as T
import t0_v3_export as export
import t0_v3_notes as notes
import t0_vocal_check as vocal


def fake_original(root, name, seed, whoop_seed=None):
    """29 bars of noise at 22050 Hz, as the lossless file; bars 21 to 28 can carry extra 'whoops'."""
    n = 29 * T.BAR // 2
    x = 0.1 * np.random.default_rng(seed).standard_normal(n)
    if whoop_seed is not None:
        x[20 * T.BAR // 2: 28 * T.BAR // 2] += 0.1 * np.random.default_rng(whoop_seed).standard_normal(8 * T.BAR // 2)
    path = Path(root) / name
    sf.write(path, x, 22050, subtype="PCM_16")
    return path


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.P = T.load_settings()
        cls.plain = fake_original(cls.tmp.name, "plain.wav", 1)
        cls.whooped = fake_original(cls.tmp.name, "whooped.wav", 1, whoop_seed=2)
        cls.mix, cls.stems, cls.drums, _, cls.orig, _ = T.build(cls.whooped, cls.P)

    def test_listener_gets_a_full_length_mix_that_does_not_clip(self):
        self.assertEqual(self.mix.shape, (29 * T.BAR, 2))
        self.assertLess(np.abs(self.mix).max(), 1.0)

    def test_drum_layer_is_the_same_whatever_the_original_holds_after_bar_4(self):
        # the whoops sit in bars 21 to 28: a layer cut only from bars 1 to 4 cannot carry them
        orig_plain, _ = T.load_original(self.plain)
        orig_whooped, _ = T.load_original(self.whooped)
        a, b = T.drum_layer(orig_plain, self.P)[:T.N], T.drum_layer(orig_whooped, self.P)[:T.N]
        # the 22050 to 44100 Hz conversion smears a little of bar 21 on into bar 4's last samples
        self.assertLess(np.abs(a - b).max(), 1e-3 * np.abs(a).max())

    def test_vocal_check_reads_the_original_as_full_of_whoops_and_v3_as_free_of_them(self):
        plain, _ = T.load_original(self.plain)
        whoops = (self.orig - plain[:T.N]).mean(1)
        with_whoops = vocal.check(self.orig.mean(1), whoops)
        v3 = vocal.check(self.mix.mean(1), whoops)
        self.assertGreater(min(with_whoops["bars_21_28"]), -1.0)
        self.assertLess(max(v3["bars_21_28"]), -25.0)
        self.assertLess(max(v3["bars_13_20_above_3k"]), -25.0)

    def test_every_pitched_part_sounds_and_only_in_its_own_bars(self):
        def bars_with_sound(stem):
            return {i + 1 for i in range(29) if np.abs(stem[i * T.BAR + 2000:(i + 1) * T.BAR - 2000]).max() > 1e-3}
        self.assertEqual(bars_with_sound(self.stems["pluck"]) - {21}, set(range(13, 21)))
        self.assertTrue(set(range(5, 13)) <= bars_with_sound(self.stems["lead"]))
        self.assertEqual(bars_with_sound(self.stems["lead"]) & set(range(14, 30)), set())
        self.assertTrue({13, 17, 25, 26} <= bars_with_sound(self.stems["mallet"]))
        self.assertEqual(bars_with_sound(self.stems["mallet"]) & set(range(1, 13)), set())
        self.assertEqual(bars_with_sound(self.stems["deep"]), set(range(1, 30)))


class Notes(unittest.TestCase):
    def bars(self, part):
        return {n["bar"] for n in notes.all_notes() if n["part"] == part}

    def test_mallet_plays_only_in_bars_13_to_20_and_25_to_26(self):
        self.assertEqual(self.bars("mallet"), set(range(13, 21)) | {25, 26})

    def test_plucked_string_plays_eight_notes_a_bar_in_bars_13_to_20(self):
        self.assertEqual(self.bars("pluck"), set(range(13, 21)))
        self.assertEqual(sum(n["part"] == "pluck" for n in notes.all_notes()), 64)

    def test_lead_ends_on_the_held_c5_in_bar_12(self):
        lead = sorted((n for n in notes.all_notes() if n["part"] == "lead"), key=lambda n: (n["bar"], n["beat"]))
        self.assertEqual(self.bars("lead"), set(range(5, 13)))
        self.assertEqual((lead[-1]["bar"], lead[-1]["midi"]), (12, 72))

    def test_deep_drum_plays_the_same_line_in_plain_bars_and_fills_in_bars_4_12_20_28(self):
        def line(bar):
            return sorted((n["beat"], n["midi"]) for n in notes.all_notes() if n["part"] == "deep" and n["bar"] == bar)
        for bar in (2, 8, 16, 21, 27, 29):
            self.assertEqual(line(bar), line(1), bar)
        for bar in (4, 12, 20, 28):
            self.assertGreater(len(line(bar)), len(line(1)), bar)

    def test_no_part_is_named_after_the_dropped_whoops(self):
        self.assertEqual({n["part"] for n in notes.all_notes()}, {"lead", "mallet", "pluck", "deep"})


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.original = fake_original(self.tmp.name, "o.wav", 3)

    def test_listening_export_writes_mix_each_part_drums_and_comparison(self):
        asked = []
        out = Path(self.tmp.name) / "listen"
        names = export.main(self.original, out, convert=asked.append)
        self.assertEqual(names, ["t0_original_then_v3", "t0_v3_deep_alone", "t0_v3_drum_layer_alone", "t0_v3_full_mix",
                                 "t0_v3_lead_alone", "t0_v3_mallet_alone", "t0_v3_pluck_alone"])
        self.assertEqual(sorted(p.name for p in asked), [n + ".wav" for n in names])
        self.assertEqual(sf.info(out / "t0_v3_full_mix.wav").frames, 29 * T.BAR)

    def test_review_export_lists_every_row_with_its_audio_and_notes(self):
        out = Path(self.tmp.name) / "review"
        export.review_export(self.original, out, convert=lambda wav: wav.rename(wav.with_suffix(".mp3")))
        doc = json.loads((out / "t0_notes.json").read_text())
        self.assertEqual((doc["track"], doc["version"]), ("sabgm_t0", "v3"))
        self.assertEqual([p["id"] for p in doc["parts"]], ["drums", "reverb", "lead", "mallet", "pluck", "deep"])
        for p in doc["parts"]:
            self.assertTrue((out / p["audio"]).exists(), p["audio"])
        self.assertTrue((out / doc["original"]).exists())
        self.assertEqual(len(doc["parts"][4]["notes"]), 64)

    def test_notes_command_writes_the_note_list_and_a_midi_file(self):
        out = Path(self.tmp.name) / "notes"
        T.cmd_notes(out)
        doc = json.loads((out / "t0_notes_v3.json").read_text())
        self.assertEqual([p["id"] for p in doc["parts"]], ["lead", "mallet", "pluck", "deep"])
        self.assertEqual((out / "sabgm_t0_transcription_v3.mid").read_bytes()[:4], b"MThd")


if __name__ == "__main__":
    unittest.main()
