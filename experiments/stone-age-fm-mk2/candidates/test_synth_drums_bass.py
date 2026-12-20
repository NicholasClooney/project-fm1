"""Headless tests for candidates.synth_drums_bass (synthetic input, no stems needed)."""
import unittest

import numpy as np

from . import build as b
from . import synth_drums_bass as m


class SynthDrumsBassTest(unittest.TestCase):
    def test_voices_are_155_bytes_for_every_target(self):
        rng = np.random.default_rng(0)
        for t in m.TARGETS:
            p = m.sample(m.SPACES[t], rng)
            v = m.make_voice(p, t == "bass")
            self.assertEqual(len(v), 155)
            self.assertLessEqual(max(v[:145]), 99)

    def test_clip_and_key_are_stable(self):
        sp = m.SPACES["kick"]
        p = m.clip({**{k: v[3] for k, v in sp.items()}, "alg": 99, "pl": -4}, sp)
        self.assertEqual((p["alg"], p["pl"]), (31, 0))
        self.assertEqual(m.key(p), m.key(dict(reversed(list(p.items())))))

    def test_hit_render_is_audible_and_scores_itself_best(self):
        rng = np.random.default_rng(1)
        voices = [m.sample(m.SPACES["kick"], rng) for _ in range(40)]
        audible = [v for v in voices if b.rms(m.render_hit(v)) > 1e-6]
        self.assertGreaterEqual(len(audible), 2)
        p, q = audible[:2]
        h = m.render_hit(p)
        self.assertGreater(b.rms(h), 1e-6)
        ref = m.hit_features(h)
        self.assertAlmostEqual(m.hit_loss(h, ref), 0.0, places=6)
        self.assertGreaterEqual(m.hit_loss(m.render_hit(q), ref), 0.0)

    def test_detect_and_classify_synthetic_hits(self):
        x = np.zeros(b.N)
        tt = np.arange(int(0.2 * b.SR)) / b.SR
        low = np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 25)
        rng = np.random.default_rng(2)
        high = 0.2 * rng.standard_normal(len(tt)) * np.exp(-tt * 60)
        for t, h in ((0.5, low), (1.5, high), (2.5, low)):
            i = int(t * b.SR)
            x[i:i + len(h)] += h
        hits = m.hits_by_class(x)
        self.assertEqual(len(hits["kick"]), 2)
        self.assertEqual(len(hits["hat"]), 1)
        for t, want in zip((0.5, 1.5), (0.5, 1.5)):
            self.assertTrue(any(abs(h - want) < 0.03 for v in hits.values() for h in v))

    def test_cleaned_bass_notes_are_window_relative(self):
        import json
        import tempfile
        from pathlib import Path
        t0 = b.START / b.SR
        rows = [dict(start_s=t0 + 1.0, dur_s=0.3, midi=31, vel=60), dict(start_s=t0 - 5, dur_s=0.3, midi=29, vel=60)]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "n.json"
            f.write_text(json.dumps(dict(notes=rows)))
            notes = m.cleaned_bass_notes(f)
        self.assertEqual(len(notes), 1)
        self.assertAlmostEqual(notes[0][0] / b.TICKS_PER_SEC, 1.0, places=2)

    def test_search_resumes_from_cache(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.jsonl"
            f.write_text('{"key": "a", "loss": 1.0, "params": {}}\n')
            self.assertEqual(list(m.load_cache(f)), ["a"])


if __name__ == "__main__":
    unittest.main()
