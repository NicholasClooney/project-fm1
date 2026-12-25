"""Tests for check_part.py on synthetic audio (no game audio, no files outside a temp folder).

    scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_check_part.py'
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_part as cp

BAR = 44100  # one second
NBARS = 4
STEPS = (0, 4, 8, 12)  # one hit per beat
TRACK = {"bar": BAR, "bars": NBARS, "repeats": [[1, 3], [2, 4]], "sections": {"1-2": "1-2", "3-4": "3-4"}}
PARTS = {
    "drum": {"name": "drum", "label": "test drum", "kind": "drum", "band": [400, 900], "bars": "1-4", "solo_bars": "1-2",
             "catalogue": [{"sound": "hit", "bar": 1, "step": 4, "len": 0.2}]},
    "tune": {"name": "tune", "label": "test melody", "kind": "pitched", "band": [1500, 3000], "bars": "1-4", "melody_notes": 23},
}
STRICT = dict(cp.LIMITS, hits=0.2, late=0.2, decay=0.2)


def song(skip=(), extra=(), gain=None, hz=600.0, decay=4000.0, late=None, level=1.0):
    """Four bars with a decaying 600 Hz hit on every beat, a quiet 2 kHz tone and a little noise.
    skip / extra: (bar, step) hits to leave out or add. gain: {(bar, step): factor}. late: {(bar, step): seconds}."""
    rng = np.random.default_rng(1)
    x = 0.01 * np.sin(2 * np.pi * 2000 * np.arange(NBARS * BAR) / cp.SR) + 0.0005 * rng.standard_normal(NBARS * BAR)
    hits = [(b, s) for b in range(1, NBARS + 1) for s in STEPS if (b, s) not in skip] + list(extra)
    for b, s in hits:
        a = (b - 1) * BAR + int((cp.step_time(BAR, s) + (late or {}).get((b, s), 0.0)) * cp.SR)
        n = min(len(x) - a, BAR // 2)
        t = np.arange(n)
        x[a:a + n] += level * (gain or {}).get((b, s), 1.0) * 0.5 * np.exp(-t / decay) * np.sin(2 * np.pi * hz * t / cp.SR)
    return np.column_stack([x, 0.7 * x])


def checker():
    return cp.Checker(song(), TRACK, PARTS)


def rows(result, part="drum"):
    return {r.check: r for r in result[part]["rows"]}


class Grid(unittest.TestCase):
    def test_steps_follow_the_swing(self):
        beat = BAR / 4 / cp.SR
        self.assertAlmostEqual(cp.step_time(BAR, 1), 0.30 * beat)
        self.assertAlmostEqual(cp.step_time(BAR, 7), 1.80 * beat)

    def test_place_names_bar_and_step(self):
        self.assertEqual(cp.place(1.0 + cp.step_time(BAR, 7) + 0.004, BAR), (2, 7, 4))
        self.assertEqual(cp.place(0.999, BAR), (2, 0, -1))  # just before the bar line belongs to the next bar
        self.assertEqual(cp.where(1.0 + cp.step_time(BAR, 7), BAR), "bar 2 step 8")

    def test_original_audio_argument(self):
        self.assertEqual(cp.parse_original_audio(["1-2", "drum=3-4"]), {"all": [1, 2], "drum": [3, 4]})
        self.assertEqual(cp.parse_original_audio(["none"]), {"all": []})


class Hits(unittest.TestCase):
    def test_a_faithful_rebuild_passes_every_check(self):
        res = checker().check(song() * 0.5, {}, limits=STRICT)  # a level offset of the whole file does not count
        r = rows(res)
        self.assertEqual(cp.verdict(res["drum"]), "PASS", [(x.check, x.text) for x in res["drum"]["rows"]])
        self.assertEqual(r["hits"].detail["missing"], [])
        self.assertEqual(r["partials"].status, "PASS")

    def test_a_missing_hit_is_named_with_bar_and_step(self):
        res = checker().check(song(skip=[(2, 8)]), {}, limits=STRICT)
        hits = rows(res)["hits"]
        self.assertEqual(hits.status, "FAIL")
        self.assertIn("missing: bar 2 step 9", hits.reasons)
        self.assertEqual(len(hits.detail["missing"]), 1)
        self.assertEqual(hits.detail["extra"], [])

    def test_an_extra_hit_is_named_with_bar_and_step(self):
        res = checker().check(song(extra=[(3, 6)]), {}, limits=STRICT)
        hits = rows(res)["hits"]
        self.assertEqual(hits.status, "FAIL")
        self.assertIn("extra: bar 3 step 7", hits.reasons)
        self.assertEqual(hits.detail["missing"], [])

    def test_a_hit_that_is_there_but_far_too_quiet_counts(self):
        res = checker().check(song(gain={(1, 4): 0.15}), {}, limits=STRICT)
        hits = rows(res)["hits"]
        self.assertEqual(hits.status, "FAIL")
        self.assertTrue(any(x.startswith("too quiet by") and x.endswith("bar 1 step 5") for x in hits.reasons), hits.reasons)

    def test_one_fault_in_many_bars_stays_under_the_limit_but_is_listed(self):
        res = checker().check(song(skip=[(2, 8)]), {}, limits=dict(STRICT, hits=0.6))
        hits = rows(res)["hits"]
        self.assertEqual(hits.status, "PASS")
        self.assertIn("missing: bar 2 step 9", hits.reasons)

    def test_the_originals_own_floor_is_taken_off(self):
        ck = checker()
        ck._floor = {"drum": dict(hits=0.5, timing=0.0, decay=0.0)}
        res = ck.check(song(skip=[(2, 8)]), {}, limits=STRICT)
        self.assertEqual(rows(res)["hits"].status, "PASS")

    def test_floor_of_a_track_that_repeats_exactly_is_zero(self):
        self.assertEqual(checker().floor()["drum"], dict(hits=0.0, timing=0.0, decay=0.0))

    def test_late_hits_fail_timing(self):
        res = checker().check(song(late={(1, 4): 0.05, (3, 8): 0.05}), {}, limits=STRICT)
        timing = rows(res)["timing"]
        self.assertEqual(timing.status, "FAIL")
        self.assertTrue(any(x.startswith("late by") and "bar 1 step 5" in x for x in timing.reasons), timing.reasons)

    def test_notes_cut_short_fail_decay(self):
        res = checker().check(song(decay=600.0), {}, limits=STRICT)
        decay = rows(res)["decay"]
        self.assertEqual(decay.status, "FAIL")
        self.assertTrue(decay.reasons[0].startswith("cut short"), decay.reasons)


class RecordingBars(unittest.TestCase):
    def test_bars_that_play_the_recording_are_left_out(self):
        res = checker().check(song(skip=[(2, 8)]), {"all": [1, 2]}, limits=STRICT)
        self.assertEqual(res["drum"]["bars"], [3, 4])
        self.assertEqual(res["drum"]["left_out"], [1, 2])
        self.assertEqual(rows(res)["hits"].status, "PASS")
        self.assertEqual(rows(res)["partials"].status, "SKIP")  # the catalogued hit lies in bar 1

    def test_a_part_declared_as_recording_is_not_checked(self):
        res = checker().check(song(skip=[(2, 8)]), {"drum": [1, 2, 3, 4]}, limits=STRICT)
        self.assertEqual(cp.verdict(res["drum"]), "recording")
        self.assertNotEqual(cp.verdict(res["tune"]), "recording")
        out = io.StringIO()
        cp.print_result("drum", PARTS["drum"], res["drum"], out)
        self.assertIn("plays the recording (by construction), not checked", out.getvalue())

    def test_a_layer_alone_is_checked_only_where_the_part_is_alone(self):
        res = checker().check(song(skip=[(4, 8)]), {}, stem=True, limits=STRICT)
        self.assertEqual(list(res), ["drum"])
        self.assertEqual(res["drum"]["bars"], [1, 2])
        self.assertEqual(rows(res)["hits"].status, "PASS")


class OtherChecks(unittest.TestCase):
    def test_a_section_that_is_too_quiet_fails_level(self):
        x = song()
        x[2 * BAR:] *= 0.5  # bars 3-4 are 6 dB down; the level match over the whole file leaves about 4 dB
        level = rows(checker().check(x, {}, limits=STRICT))["level"]
        self.assertEqual(level.status, "FAIL")
        self.assertTrue(any("bars 3-4" in r and "quieter" in r for r in level.reasons), level.reasons)

    def test_a_part_on_the_wrong_side_fails_stereo(self):
        x = song()
        stereo = rows(checker().check(x[:, ::-1] * [0.2, 1.0], {}, limits=STRICT))["stereo"]
        self.assertEqual(stereo.status, "FAIL")
        self.assertIn("further right", stereo.reasons[0])

    def test_a_partial_at_the_wrong_frequency_fails(self):
        part = rows(checker().check(song(hz=700.0), {}, limits=STRICT))["partials"]
        self.assertEqual(part.status, "FAIL")
        self.assertIn("hit (bar 1 step 5)", part.reasons[0])
        self.assertIn("600 Hz", part.reasons[0])
        self.assertIn("700 Hz", part.reasons[0])

    def test_partials_finds_the_strongest_peaks(self):
        t = np.arange(8820) / cp.SR
        found = cp.partials(np.sin(2 * np.pi * 822 * t) + 0.5 * np.sin(2 * np.pi * 1910 * t), 300, 5000)
        self.assertAlmostEqual(found[0][0], 822, delta=4)
        self.assertAlmostEqual(found[1][0], 1910, delta=4)
        self.assertAlmostEqual(found[1][1], -6, delta=1)

    def test_note_count_against_the_melody(self):
        part = PARTS["tune"]
        self.assertEqual(cp.check_note_count(part, 23).status, "PASS")
        self.assertEqual(cp.check_note_count(part, 289).status, "FAIL")
        self.assertEqual(cp.check_note_count(part, 20).status, "FAIL")
        self.assertEqual(cp.check_note_count(part, None).status, "SKIP")
        self.assertEqual(cp.check_note_count(PARTS["drum"], 5).status, "SKIP")
        res = checker().check(song(), {}, note_counts={"tune": 289}, limits=STRICT)
        self.assertEqual(rows(res, "tune")["notes"].status, "FAIL")


class Manifest(unittest.TestCase):
    def test_parts_file_matches_the_pairs_file(self):
        parts = cp.load_parts()
        pairs = json.loads(Path(cp.DEFAULT_PAIRS).read_text())
        for name, t in parts["tracks"].items():
            self.assertIn(name, pairs["tracks"])
            for p in t["parts"].values():
                self.assertLess(p["band"][0], p["band"][1])
                self.assertLessEqual(max(cp.es.parse_bars(p["bars"])), pairs["tracks"][name]["bars"])
                for c in p.get("catalogue", []):
                    self.assertIn(c["step"], range(16))
        for run in parts["runs"]:
            self.assertIn(run["track"], parts["tracks"])
            self.assertFalse(run["file"].startswith(("/", "~")))
            cp.parse_original_audio(run.get("original_audio", {}))
            for part in run.get("note_count", {}):
                self.assertIn(part, parts["tracks"][run["track"]]["parts"])


class CommandLine(unittest.TestCase):
    def test_check_prints_reasons_and_fails_the_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            sf.write(d / "orig.wav", song(), cp.SR, subtype="FLOAT")
            sf.write(d / "good.wav", song(), cp.SR, subtype="FLOAT")
            sf.write(d / "bad.wav", song(skip=[(1, 8), (2, 8), (3, 8), (4, 8)]), cp.SR, subtype="FLOAT")
            (d / "parts.json").write_text(json.dumps({"tracks": {"x": {"parts": PARTS}}, "runs": []}))
            (d / "pairs.json").write_text(json.dumps({"tracks": {"x": dict(TRACK, original="orig.wav", others=[])}}))
            base = ["check", "--parts", str(d / "parts.json"), "--pairs", str(d / "pairs.json"), "--set", str(d),
                    "--track", "x", "--part", "drum", "--original-audio", "none"]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cp.main(base + [str(d / "good.wav")]), 0)
                self.assertEqual(cp.main(base + [str(d / "bad.wav")]), 1)
            text = out.getvalue()
            self.assertIn("bars 1-4: PASS", text)
            self.assertIn("bars 1-4: FAIL", text)
            self.assertIn("missing: bar 1 step 9", text)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cp.main(base[:-2] + [str(d / "good.wav")])  # --original-audio is required


if __name__ == "__main__":
    unittest.main()
