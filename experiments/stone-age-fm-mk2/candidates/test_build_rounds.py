"""Light tests for the round builder and the notes loader (synthetic audio, no inputs needed)."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from . import build as b
from . import build_rounds as br
from . import search_other as so


class RoundsTest(unittest.TestCase):
    def test_notes_json_to_ticks(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "n.json"
            p.write_text(json.dumps([{"start_s": 1.0, "dur_s": 0.5, "midi": 60, "vel": 90},
                                     {"start_s": 0.5, "dur_s": 0.25, "midi": 62, "vel": 80}]))
            n = so.notes_from_json(p)
        self.assertEqual([x[1] for x in n], [62, 60])  # sorted by start
        self.assertEqual(n[1][0], round(b.TICKS_PER_SEC))

    def test_spread_pick_skips_near_duplicates(self):
        feats = {1: np.zeros((5, 4)), 2: np.zeros((5, 4)) + 0.1, 3: np.zeros((5, 4)) + 9.0}
        rows = [dict(params=i, loss=l) for i, l in ((1, 0.1), (2, 0.2), (3, 0.3))]
        got = br.spread_pick(rows, lambda p: feats[p], 3, min_db=2.0)
        self.assertEqual([r["params"] for r in got], [1, 3])

    def test_write_round_drops_duplicate_mix_and_layout(self):
        rng = np.random.default_rng(1)
        anchor, x, y = (rng.standard_normal(b.N) * 0.1 for _ in range(3))
        orig = rng.standard_normal(b.N) * 0.1
        E = [(anchor, "control", "anchor", True, None), (x, "emu", "x", False, {"a": 1}),
             (x + 1e-4 * y, "emu", "dup", False, {"a": 2}), (y, "emu", "y", False, {"a": 3})]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "round9" / "candidates"
            m = br.write_round(out, E, orig, anchor)
            self.assertEqual([c["id"] for c in m["candidates"]], ["r9-01", "r9-02", "r9-03"])
            self.assertEqual(m["dropped_near_duplicates"], 1)
            for name in ("original.wav", "r9-01.wav", "manifest.json", "params.json"):
                self.assertTrue((out / name).exists())


class RoundNumbers(unittest.TestCase):
    def test_default_rounds_do_not_collide_with_rounds_3_and_4(self):
        self.assertEqual(br.DEFAULT_ROUNDS, [5, 6, 7])


if __name__ == "__main__":
    unittest.main()
