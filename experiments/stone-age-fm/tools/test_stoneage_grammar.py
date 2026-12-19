import json
import re
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "profiles" / "stoneage-grammar.json"
TOP = {"name", "tempo_bpm", "steps_per_bar", "forms", "tonics", "modes", "progressions",
       "motif", "bass", "accompaniment", "percussion", "layers", "scenes"}
FIGURES = {"arp_up", "arp_down", "alberti", "block", "pulse"}


class GrammarTests(unittest.TestCase):
    def grammars(self):
        data = json.loads(PATH.read_text())
        scenes = data["scenes"]
        return [("default", data)] + list(scenes.items())

    def rhythm(self, table, steps):
        self.assertTrue(table)
        for cell, weight in table.items():
            self.assertRegex(cell, f"^[x.]{{{steps}}}$")
            self.assertIn("x", cell)
            self.assertGreater(weight, 0)

    def test_conforms_to_schema(self):
        for name, g in self.grammars():
            with self.subTest(grammar=name):
                steps = g.get("steps_per_bar", 16)
                self.assertLessEqual(set(g) - {"scenes"}, TOP)
                self.assertLessEqual(g["tempo_bpm"][0], g["tempo_bpm"][1])
                for form in g["forms"]:
                    self.assertRegex(form["sections"], "^[A-Z]+$")
                for mode, spec in g["modes"].items():
                    self.assertEqual(spec["scale"], sorted(spec["scale"]))
                    self.assertGreater(spec["weight"], 0)
                    for loop in g["progressions"][mode]:
                        self.assertTrue(all(0 <= d < len(spec["scale"]) for d in loop))
                self.assertLessEqual(set(g["progressions"]), set(g["modes"]))
                self.rhythm(g["motif"]["rhythm_cells"], steps)
                self.rhythm(g["bass"]["patterns"], steps)
                for kind in ("kick", "snare", "hat"):
                    self.rhythm(g["percussion"][kind], steps)
                self.assertLessEqual(set(g["accompaniment"]["figures"]), FIGURES)
                channels = [layer["channel"] for layer in g["layers"].values()]
                self.assertEqual(len(channels), len(set(channels)))
                for key in g["motif"]["interval_weights"]:
                    int(key)
                self.assertGreaterEqual(len(g["motif"]["interval_weights"]), 4)

    def test_no_long_sequences(self):
        # Abstract rules only: every table has several entries, no melody stored.
        for name, g in self.grammars():
            with self.subTest(grammar=name):
                self.assertGreaterEqual(len(g["bass"]["patterns"]), 3)
                self.assertGreaterEqual(len(g["motif"]["rhythm_cells"]), 3)
                self.assertTrue(all(len(loop) <= 8 for loops in g["progressions"].values() for loop in loops))


if __name__ == "__main__":
    unittest.main()
