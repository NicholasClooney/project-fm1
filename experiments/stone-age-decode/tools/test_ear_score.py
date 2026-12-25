"""Tests for ear_score.py on synthetic audio (no game audio, no files outside a temp folder).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_ear_score.py'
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
import ear_score as es

BAR = 22050  # half a second
NBARS = 6
FAST = {n: es.MEASURES[n] for n in ("tone", "hits", "mod", "stereo")}


def song(seed, shift=0.0, noise=0.0, tone_hz=330.0):
    """Six bars of decaying hits (left-heavy) over a quiet tone. Bars repeat in pairs (1,3), (2,4), (5,6)."""
    rng = np.random.default_rng(seed)
    t = np.arange(BAR) / es.SR
    patterns = [sorted(rng.choice(8, size=4, replace=False)) for _ in range(3)]
    order = np.array([0, 1, 0, 1, 2, 2])
    out = []
    for i, p in enumerate(order):
        x = 0.02 * np.sin(2 * np.pi * tone_hz * t)
        for step in patterns[p]:
            s = int((step / 8 + shift) * BAR)
            n = BAR - s
            x[s:] += 0.5 * np.exp(-np.arange(n) / 800.0) * np.sin(2 * np.pi * (900 + 150 * step) * np.arange(n) / es.SR)
        out.append(x + 0.002 * np.random.default_rng(100 * seed + i).standard_normal(BAR))
    mono = np.concatenate(out)
    pan = np.repeat(rng.uniform(0.2, 1.0, NBARS // 2)[order], BAR)  # each pattern has its own place left to right
    stereo = np.column_stack([mono, pan * mono])
    return stereo + noise * np.random.default_rng(seed + 7).standard_normal(stereo.shape)


def track(measures=FAST):
    return es.Track(song(1), BAR, NBARS, [(1, 3), (2, 4), (5, 6)], [song(2, tone_hz=500.0), song(3, tone_hz=210.0)], measures)


class Helpers(unittest.TestCase):
    def test_bar_lists_round_trip(self):
        self.assertEqual(es.parse_bars("1-4, 21-22,9"), [1, 2, 3, 4, 9, 21, 22])
        self.assertEqual(es.parse_bars(""), [])
        self.assertEqual(es.bars_text([21, 1, 2, 3, 9]), "1-3,9,21")
        self.assertEqual(es.bars_text([]), "none")

    def test_hit_errors_cost_the_cap_for_a_missing_hit(self):
        self.assertEqual(es.hit_errors([0.10, 0.50], [0.11])[1], 0.08)
        self.assertAlmostEqual(es.hit_errors([0.10], [0.11])[0], 0.01)
        self.assertEqual(es.hit_errors([0.10], []), [0.08])

    def test_judge(self):
        self.assertEqual(es.judge("ordered", 60, 70, 1), "agrees")
        self.assertEqual(es.judge("ordered", 70, 60, 1), "disagrees")
        self.assertEqual(es.judge("ordered", 70, 70.5, 1), "tied")
        self.assertEqual(es.judge("same", 70, 70.5, 1), "agrees")
        self.assertEqual(es.judge("same", 70, 75, 1), "disagrees")
        self.assertEqual(es.judge("ordered", float("nan"), 1, 1), "n/a")

    def test_grade(self):
        cell = lambda w, b, v: dict(worse=w, better=b, verdict=v)
        kinds = ["ordered", "ordered"]
        self.assertEqual(es.grade([cell(1, 5, "agrees"), cell(2, 9, "agrees")], kinds), "KEEP")
        self.assertEqual(es.grade([cell(1, 5, "agrees"), cell(2, 2.5, "tied")], kinds), "weak")
        self.assertTrue(es.grade([cell(1, 5, "agrees"), cell(2.5, 2, "tied")], kinds).startswith("drop (cannot"))
        self.assertTrue(es.grade([cell(1, 5, "agrees"), cell(9, 2, "disagrees")], kinds).startswith("drop (1 against"))


class Scale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = track()

    def test_higher_is_closer(self):
        good = es.Render(self.t, song(1, noise=0.003))
        bad = es.Render(self.t, song(1, shift=0.03, noise=0.02))
        bars = range(1, NBARS + 1)
        g, b = es.score_bars(good, bars), es.score_bars(bad, bars)
        for name in FAST:
            self.assertGreater(g[name], b[name], name)
        self.assertGreater(es.combined(g, ("hits", "mod", "stereo")), es.combined(b, ("hits", "mod", "stereo")))

    def test_scale_ends(self):
        for name in FAST:
            self.assertAlmostEqual(self.t.closeness(name, self.t.same[name]), 100.0)
            self.assertAlmostEqual(self.t.closeness(name, self.t.other[name]), 0.0)

    def test_level_does_not_matter(self):
        a = es.score_bars(es.Render(self.t, song(1, noise=0.01)), [1, 2])
        b = es.score_bars(es.Render(self.t, 0.25 * song(1, noise=0.01)), [1, 2])
        for name in FAST:
            self.assertAlmostEqual(a[name], b[name], places=3)

    def test_the_recording_itself_is_never_scored(self):
        r = es.Render(self.t, song(1))
        self.assertEqual(r.rebuilt_bars(), [])

    def test_copied_and_declared_bars_are_left_out(self):
        mix = song(1, shift=0.03, noise=0.02)
        mix[:2 * BAR] = song(1)[:2 * BAR]  # bars 1 and 2 play the recording
        r = es.Render(self.t, mix, original_audio_bars=[6])
        self.assertEqual(r.rebuilt_bars(), [3, 4, 5])
        self.assertEqual(set(r.copied_bars()) - {6}, {1, 2})

    def test_a_clip_scores_like_the_same_bars_of_the_full_render(self):
        mix = song(1, shift=0.02, noise=0.01)
        full = es.score_bars(es.Render(self.t, mix), [3, 4])
        clip = es.Render(self.t, mix[2 * BAR:4 * BAR], offset_bar=3)
        self.assertEqual(clip.have, [3, 4])
        for name, v in es.score_bars(clip, [3, 4]).items():
            self.assertAlmostEqual(v, full[name], places=6)


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        files = {"orig.wav": song(1), "o2.wav": song(2, tone_hz=500.0), "o3.wav": song(3, tone_hz=210.0),
                 "good.wav": song(1, noise=0.003), "bad.wav": song(1, shift=0.03, noise=0.02)}
        half = song(1, shift=0.03, noise=0.02)
        half[:2 * BAR] = song(1)[:2 * BAR]
        files["half.wav"] = half
        for name, x in files.items():
            sf.write(d / name, x, es.SR, subtype="FLOAT")
        man = {"tracks": {"x": {"original": "orig.wav", "bar": BAR, "bars": NBARS, "repeats": [[1, 3], [2, 4], [5, 6]],
                                "others": ["o2.wav", "o3.wav"], "sections": {"1-2": "1-2", "3-6": "3-6"}}},
               "versions": {"good": {"track": "x", "file": "good.wav"}, "bad": {"track": "x", "file": "bad.wav"},
                            "half": {"track": "x", "file": "half.wav", "original_audio_bars": "1-2"}},
               "pairs": [{"id": "p1", "kind": "ordered", "worse": "bad", "better": "good"},
                         {"id": "p2", "kind": "ordered", "worse": "good", "better": "bad"},
                         {"id": "p3", "kind": "ordered", "worse": "half", "better": "good"}]}
        self.manifest = d / "pairs.json"
        self.manifest.write_text(json.dumps(man))
        self.dir = d

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = es.main(list(argv))
        return code, out.getvalue()

    def test_score_prints_its_direction_and_leaves_out_the_recording(self):
        code, text = self.run_cli("score", "--manifest", str(self.manifest), "--set", str(self.dir), "--track", "x",
                                  "--original-audio-bars", "none", str(self.dir / "half.wav"), str(self.dir / "orig.wav"))
        self.assertEqual(code, 0)
        self.assertTrue(text.startswith("direction: HIGHER IS CLOSER. 100% = the original against its own repeated bars"))
        self.assertIn("(higher = closer)", text)
        self.assertIn("measured as a copy of the recording (closer than its own repeat): bars 1-2", text)
        self.assertIn("1-2               plays the recording (by construction), not scored", text)
        self.assertIn("REBUILT", text)
        self.assertIn("no rebuilt bars: nothing to score", text)  # the original itself

    def test_score_needs_the_original_audio_bars(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            es.main(["score", "--manifest", str(self.manifest), "--set", str(self.dir), "--track", "x", "a.wav"])

    def test_pairs_say_which_measures_rank_like_the_ear(self):
        man, _, renders = es.load_set(self.manifest, self.dir, FAST)
        rows = es.run_pairs(man, renders)
        by = {(r["pair"], r["scope"]): r for r in rows}
        self.assertEqual(by[("p1", "heard")]["measures"]["hits"]["verdict"], "agrees")
        self.assertEqual(by[("p2", "heard")]["measures"]["hits"]["verdict"], "disagrees")
        # the half-copied version is compared on the bars both versions rebuilt
        self.assertEqual(by[("p3", "rebuilt")]["bars"], "3-6")
        self.assertEqual(by[("p3", "heard")]["bars"], "1-6")
        self.assertEqual(es.survivors(rows), [])  # p1 and p2 contradict each other: nothing survives
        self.assertEqual(set(es.survivors([r for r in rows if r["pair"] != "p2"])) >= {"hits"}, True)

    def test_pairs_output_starts_with_the_direction(self):
        code, text = self.run_cli("pairs", "--manifest", str(self.manifest), "--set", str(self.dir))
        self.assertEqual(code, 0)
        self.assertTrue(text.startswith("direction: HIGHER IS CLOSER"))
        self.assertIn("scope: rebuilt bars", text)


if __name__ == "__main__":
    unittest.main()
