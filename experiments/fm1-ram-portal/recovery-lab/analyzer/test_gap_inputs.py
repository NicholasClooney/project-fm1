import csv
import json
import unittest

from flashmap import PROFILES, S, overlap
from gap_inputs import REPORT, hub_target, partitions, targets


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = list(targets())
        cls.hub, cls.local = rows[:530], rows[530:]

    def test_snapshot(self):
        self.assertEqual(len({r["id"] for r in self.hub}), 530)
        self.assertEqual(len({r["sha256"] for r in self.hub}), 529)
        self.assertEqual([r["rank"] for r in self.hub], list(range(1, 531)))
        self.assertEqual(self.hub[0]["installs"], 24063)
        self.assertEqual(sum(r["installs"] is None for r in self.hub), 71)
        for i, row in enumerate(self.hub):
            self.assertIsNone(row["windows"])
            self.assertIsNone(row["install_end"])
            self.assertTrue(row["claims"] or "VM" in row["refs"][-1])
            self.assertEqual(bool(row["provisional"]), i < 20)
            if i < 20:
                self.assertEqual(set(row["provisional"]), set(row) - {"provisional"})
                self.assertTrue(any("/blob/" in ref for ref in row["provisional"]["refs"]))

    def test_identity_not_rank(self):
        cache = json.loads((REPORT / "cache.json").read_text())
        with (REPORT / "FM1-Hub-530.csv").open(encoding="utf-8-sig") as stream:
            row = list(csv.DictReader(stream))[10]
        self.assertIsNotNone(hub_target(row, 99, cache)["provisional"])
        other_sha = self.hub[0]["sha256"]
        for changed in [dict(row, ID="other"), dict(row, SHA256=other_sha), dict(row, 版本="new")]:
            cache["by_id"][changed["ID"]] = changed["SHA256"]
            self.assertIsNone(hub_target(changed, 11, cache)["provisional"])

    def test_physical_ranges(self):
        row = dict(VM="0x97000–0xE8FFF", BTIF="", USR="")
        table = {"VM": [0x97000, 0x52000], "app.bin": [288, 123],
                 "app_area_head": [0x2000120, 8]}
        self.assertEqual(partitions(row, table), {"VM": (0x97000, 0xE9000)})
        with self.assertRaises(ValueError):
            partitions(dict(row, VM="0x97000–0xE9000"), table)

    def test_reviewed_starts(self):
        expected = {"amb": [9, 1], "fmini": [9, 1], "obervave": [9, 1],
                    "mutable": [9, 1], "frasil": [46, 38], "h1": [42, 34],
                    "niagara": [53, 45]}
        for row in self.hub[:20]:
            source = row["provisional"]
            (lo, hi), = source["windows"]
            counts = [sum(not any(overlap(x, x + size, a, b) for a, b, _ in source["claims"])
                          for x in range(lo, hi - size + 1, S)) for size in (8*S, 16*S)]
            self.assertEqual(counts, expected.get(row["id"], [0, 0]), row["id"])

    def test_profiles_separate(self):
        self.assertEqual(len(self.local), len(PROFILES))
        for row, profile in zip(self.local, PROFILES):
            self.assertIsNone(row["rank"])
            self.assertIsNone(row["installs"])
            for pin in profile["references"].values():
                self.assertTrue(any(pin["sha256"] in ref for ref in row["refs"]))
        self.assertEqual(self.local[0]["install_end"], 0x93000)
        self.assertEqual(self.local[0]["sha256"], PROFILES[0]["fwsc_sha256"])
