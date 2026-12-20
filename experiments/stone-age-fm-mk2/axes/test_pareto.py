import unittest

from . import pareto


def row(n, t, s, l, key=None):
    return dict(key=key or f"{n}{t}{s}{l}", scores=dict(notes=n, timbre=t, space=s, level=l))


class ParetoTest(unittest.TestCase):
    def test_front_drops_dominated_and_keeps_tradeoffs(self):
        a, b_, c = row(0.5, 5, 1, 1), row(0.6, 4, 1, 1), row(0.7, 6, 2, 2)
        keys = {r["key"] for r in pareto.front([a, b_, c])}
        self.assertEqual(keys, {a["key"], b_["key"]})

    def test_front_merges_cells_and_skips_nan(self):
        a, near = row(0.5, 5, 1, 1, "a"), row(0.5001, 5.01, 1.001, 1.001, "near")
        nan = row(float("nan"), 1, 1, 1, "nan")
        self.assertEqual(len(pareto.front([a, near, nan])), 1)

    def test_pick_steps_finds_single_axis_differences(self):
        base = row(0.5, 5, 1, 1, "base")
        lvl = row(0.5, 5, 1, 4.5, "lvl")  # level differs by 3.5 dB, others equal
        both = row(0.9, 5, 1, 4.5, "both")  # differs on notes as well: not a one-axis step
        picks = pareto.pick_steps(base, [base, lvl, both])
        self.assertEqual(picks["level"]["key"], "lvl")
        self.assertIsNone(picks["notes"])

    def test_pick_steps_prefers_the_better_side(self):
        base = row(0.5, 5, 1, 5, "base")
        worse, better = row(0.5, 5, 1, 9, "worse"), row(0.5, 5, 1, 1.5, "better")
        self.assertEqual(pareto.pick_steps(base, [worse, better])["level"]["key"], "better")

    def test_balanced(self):
        rows = [row(0.5, 5, 1, 1, "a"), row(0.2, 20, 1, 1, "b")]
        scale = dict(notes=0.1, timbre=1, space=1, level=1)
        self.assertEqual(pareto.balanced(rows, scale)["key"], "a")


if __name__ == "__main__":
    unittest.main()
