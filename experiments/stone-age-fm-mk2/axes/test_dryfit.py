import tempfile
import unittest
from pathlib import Path

import numpy as np

from candidates import build as b
from . import dryfit as df
from . import partials as pt
from . import params as pm
from candidates import search as s

T = np.arange(b.N) / b.SR


def note(pitch, amps, decay, onset=0.01, detune_cents=0.0):
    f0 = 440 * 2 ** ((pitch - 69) / 12)
    x = np.zeros(b.N)
    for h, a in zip((1, 2, 3, 4, 6, 8), amps):
        f = f0 * h * 2 ** (detune_cents * (h > 1) / 1200)
        x += a * np.sin(2 * np.pi * f * T) * np.exp(-decay * h * np.clip(T - onset, 0, None)) * (T >= onset)
    return x


class PartialsTest(unittest.TestCase):
    def test_same_note_is_distance_zero_and_tilt_is_far(self):
        a = pt.tracks(note(60, (1, .5, .3, .2, .1, .05), 3), 60, 0.01)
        same = pt.tracks(note(60, (1, .5, .3, .2, .1, .05), 3), 60, 0.01)
        thin = pt.tracks(note(60, (1, .01, .01, .01, .01, .01), 3), 60, 0.01)
        self.assertLess(pt.distance(a, same), 1e-6)
        self.assertGreater(pt.distance(a, thin), 5)

    def test_faster_decay_of_upper_partials_is_seen_over_time(self):
        slow = pt.tracks(note(60, (1, .5, .5, .5, .5, .5), 1), 60, 0.01)
        fast = pt.tracks(note(60, (1, .5, .5, .5, .5, .5), 8), 60, 0.01)
        self.assertGreater(pt.distance(slow, fast), 3)

    def test_detune_is_read_in_cents_and_penalised(self):
        a = pt.tracks(note(60, (1, .5, .5, .5, .5, .5), 2), 60, 0.01)
        d = pt.tracks(note(60, (1, .5, .5, .5, .5, .5), 2, detune_cents=20), 60, 0.01)
        self.assertGreater(np.abs(d[1][1:]).mean(), 10)
        self.assertGreater(pt.distance(a, d), 1.0)

    def test_missing_partial_gives_no_garbage_cents(self):
        c = pt.tracks(note(60, (1, 0, 0, 0, 0, 0), 2), 60, 0.01)
        self.assertLess(np.abs(c[1]).max(), 100)


class DryfitTest(unittest.TestCase):
    def test_split_alternates(self):
        self.assertEqual(df.split([88, 58, 62, 69]), ([58, 69], [62, 88]))

    def test_write_rank_bank_saves_c11_and_sorted_voices(self):
        import json
        targets = {58: pt.tracks(note(58, (1, .5, .3, .2, .1, .05), 3), 58, 0.01), 62: pt.tracks(note(62, (1, .5, .3, .2, .1, .05), 3), 62, 0.01)}
        orig = df.rank_bank
        df.rank_bank = lambda d, t: [(2.0, 3.0, "a"), (5.0, 6.0, "b")]
        try:
            with tempfile.TemporaryDirectory() as d:
                doc = df.write_rank_bank(d, targets, "T", ("good",), out=Path(d) / "r.json")
                self.assertEqual(json.loads((Path(d) / "r.json").read_text()), doc)
        finally:
            df.rank_bank = orig
        self.assertEqual([v["name"] for v in doc["voices"]], ["a", "b"])
        self.assertEqual(doc["train_pitches"], [58])
        self.assertIn("train", doc["c11"])

    def test_clip_keeps_only_voice_keys_in_range(self):
        q = df.clip(s.base_params())
        self.assertEqual(set(q), set(df.VOICE_KEYS))
        self.assertEqual(q, df.clip(q))

    def test_run_with_fake_evaluator_resumes_and_stops(self):
        class Clock:
            t = 0.0

            def __call__(self):
                Clock.t += 40
                return Clock.t

        fake = lambda pts: [dict(key=s.key(p), params=p, train=float(p["lvl0"]) / 10, valid=1.0) for p in pts]
        with tempfile.TemporaryDirectory() as d:
            lines = []
            c = df.run(fake, Path(d), "t", [df.clip(s.base_params())], 2, 1, max_min=6, plateau_min=60, clock=Clock(), say=lines.append)
            self.assertGreater(len(c), 100)
            self.assertIn("end reason: wall cap", lines[-1])
            n = len(c)
            lines2 = []
            df.run(fake, Path(d), "t", [], 2, 1, max_min=1, plateau_min=60, clock=Clock(), say=lines2.append)
            self.assertIn(f"cached {n}", lines2[0])


if __name__ == "__main__":
    unittest.main()
