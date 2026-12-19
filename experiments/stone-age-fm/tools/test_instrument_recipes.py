import unittest

from instrument_recipes import recipe


class RecipeTest(unittest.TestCase):
    def test_flute_with_slow_attack_and_noise_raises_feedback(self):
        r = recipe("flute", "other", {"attack_s": 0.2, "sustain": 0.9}, {"noisiness_flatness": 0.02})
        self.assertGreaterEqual(r["feedback_0_to_7"], 5)
        self.assertTrue(any("slow attack" in n for n in r["measured_notes"]))

    def test_odd_dominant_spectrum_switches_ratio(self):
        r = recipe("synthesizer", "other", {}, {"odd_even_ratio": 2.7})
        self.assertTrue(r["carrier_modulator_ratio"].startswith("1:2"))

    def test_unknown_label_uses_fallback(self):
        self.assertEqual(recipe("kazoo", "other", {}, {})["family"], "generic")


if __name__ == "__main__":
    unittest.main()
