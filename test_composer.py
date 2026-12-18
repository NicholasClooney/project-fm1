import random
import unittest

import composer

SAMPLE = {
    "name": "sample",
    "forms": [{"sections": "AABA", "bars_per_section": [4, 8]}],
    "tonics": [38],
    "modes": {"minor": {"scale": [0, 2, 3, 5, 7, 8, 10], "weight": 1}},
    "progressions": {"minor": [[0, 5, 3, 4]]},
}


def piece(seed, grammar=SAMPLE):
    return composer.compose(grammar, random.Random(seed))


def reference_of(p):
    return composer.read_midi(composer.to_midi(p))


class ComposeTests(unittest.TestCase):
    def test_same_seed_same_midi(self):
        self.assertEqual(composer.to_midi(piece(4)), composer.to_midi(piece(4)))
        self.assertNotEqual(composer.to_midi(piece(4)), composer.to_midi(piece(5)))

    def test_form_and_length(self):
        for seed in range(20):
            p = piece(seed)
            self.assertEqual(p.form, "AABA")
            self.assertTrue(16 <= p.bars <= 32 and p.bars % 4 == 0)

    def test_layers_stay_in_register_and_in_the_bar_grid(self):
        g = {**composer.DEFAULT_GRAMMAR, **SAMPLE}
        for seed in range(10):
            p = piece(seed)
            end = p.bars * p.steps_per_bar
            for layer, notes in p.layers.items():
                self.assertTrue(notes, layer)
                for n in notes:
                    self.assertTrue(0 <= n.start < end and n.dur >= 1, (layer, n))
                    self.assertTrue(1 <= n.velocity <= 127)
            low, high = g["motif"]["register"]
            self.assertTrue(all(low - 1 <= n.pitch <= high + 1 for n in p.layers["lead"]))
            low, high = g["bass"]["register"]
            self.assertTrue(all(low <= n.pitch <= high for n in p.layers["bass"]))

    def test_ends_on_tonic(self):
        for seed in range(10):
            p = piece(seed)
            last = max(p.layers["lead"], key=lambda n: n.start)
            self.assertIn((last.pitch - p.tonic) % 12, (0, 3, 7))
            bass = [n for n in p.layers["bass"] if n.start >= (p.bars - 1) * p.steps_per_bar]
            self.assertEqual((bass[0].pitch - p.tonic) % 12, 0)

    def test_repeated_section_reuses_its_motif_rhythm(self):
        p = piece(2)
        per = p.bars // 4
        spb = p.steps_per_bar

        def first_bar(section):
            return [n.start - section * per * spb for n in p.layers["lead"]
                    if section * per * spb <= n.start < section * per * spb + spb]
        self.assertEqual(first_bar(0), first_bar(1))

    def test_drums_use_gm_notes_on_channel_9(self):
        p = piece(1)
        self.assertEqual({n.pitch for n in p.layers["percussion"]} - {36, 38, 42}, set())
        data = composer.to_midi(p)
        _, notes = composer.read_midi(data)
        channels = {n[3] for n in notes}
        self.assertEqual(channels, {0, 1, 2, 9})
        self.assertEqual({n[2] for n in notes if n[3] == 9}, {n.pitch for n in p.layers["percussion"]})


class MidiTests(unittest.TestCase):
    def test_round_trip(self):
        p = piece(7)
        tpq, notes = composer.read_midi(composer.to_midi(p))
        self.assertEqual(tpq, composer.TPQ)
        total = sum(len(v) for v in p.layers.values())
        self.assertEqual(len(notes), total)
        tps = composer.TPQ * 4 // p.steps_per_bar
        lead = [n for n in notes if n[3] == 0]
        first = min(p.layers["lead"], key=lambda n: n.start)
        self.assertEqual(lead[0][0], first.start * tps)
        self.assertEqual(lead[0][2], first.pitch)


class OriginalityTests(unittest.TestCase):
    def test_copy_of_reference_fails(self):
        p = piece(5)
        report = composer.check_original(p, [reference_of(p)])
        self.assertFalse(report.ok)
        self.assertGreaterEqual(report.melodic_bars, 4)
        self.assertEqual(report.overlap, 1.0)

    def test_transposed_copy_still_fails(self):
        p = piece(5)
        shifted = p._replace(layers={k: [n._replace(pitch=n.pitch + 5) for n in v]
                                     for k, v in p.layers.items()})
        self.assertFalse(composer.check_original(p, [reference_of(shifted)]).ok)

    def test_unrelated_music_passes(self):
        # A reference with one long note per bar shares no melody, rhythm or n-gram.
        p = piece(6)
        spb = p.steps_per_bar
        notes = [composer.Note(i * spb, spb, 50 + i % 7, 80) for i in range(24)]
        other = p._replace(layers={**p.layers, "lead": notes, "bass": notes})
        report = composer.check_original(p, [reference_of(other)])
        self.assertTrue(report.ok, report)

    def test_generate_retries_until_original(self):
        grammar = {**SAMPLE}
        base = piece_for = composer.compose(grammar, random.Random(0 * 1000 + 0))
        refs = [reference_of(base)]
        found, report = composer.generate(grammar, 0, refs)
        self.assertTrue(report.ok)
        self.assertNotEqual(found.seed, (0, 0))
        self.assertEqual(composer.check_original(found, refs).ok, True)

    def test_generate_gives_up(self):
        p = piece(0)
        with self.assertRaises(RuntimeError):
            composer.generate(SAMPLE, 0, [reference_of(p)], attempts=1)


class CliTests(unittest.TestCase):
    def test_cli_writes_reproducible_file(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.mid", Path(d) / "b.mid"
            composer.main(["--seed", "9", "--out", str(a)])
            composer.main(["--seed", "9", "--out", str(b)])
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(a.read_bytes()[:4], b"MThd")
            c = Path(d) / "c.mid"
            composer.main(["--seed", "9", "--out", str(c), "--reference", str(a)])
            self.assertNotEqual(a.read_bytes(), c.read_bytes())


if __name__ == "__main__":
    unittest.main()
