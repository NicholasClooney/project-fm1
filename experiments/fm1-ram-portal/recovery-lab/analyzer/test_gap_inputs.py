import csv
import json
import unittest

from unittest.mock import patch

from flashmap import PROFILES, S, overlap

from gaps import report
from gap_inputs import REPORT, hub_target, partitions, targets, top10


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

    def test_dynamic_review(self):
        cache = json.loads((REPORT / "cache.json").read_text())
        with (REPORT / "FM1-Hub-530.csv").open(encoding="utf-8-sig") as stream:
            row = next(csv.DictReader(stream))
        key = row["ID"]
        review = dict(top10()[key], windows=[(0xA0000, 0xB4000), (0xC0000, 0xC8000)],
                      claims=[], unknowns=["synthetic blocker"])
        with patch.dict(top10(), {key: review}):
            for changed in [dict(row, 版本="new"), dict(row, 证据链接="")]:
                self.assertIsNone(hub_target(changed, 1, cache)["provisional"])
            target = hub_target(row, 99, cache)
            self.assertIsNone(target["windows"])
            for windows in [[*review["windows"], (0, S)], [(0xE0000, 0x100000)],
                            [(0xB0000, 0xB0000)]]:
                with patch.dict(review, windows=windows):
                    self.assertIsNone(hub_target(row, 1, cache)["provisional"])
            review["windows"] = []
            unknown = hub_target(row, 1, cache)
            review["windows"] = [(0xA0000, 0xA1000)]
            zero = hub_target(row, 2, cache)
        data = report([target, unknown, zero], dict(slim=32, full=64, extended=80))
        source = data["hub"][-1]["provisional"]
        self.assertEqual(source["largest"]["kib"], 80)
        self.assertEqual(source["fits"], dict(slim=14, full=5, extended=1))
        self.assertIn("synthetic blocker", source["unknowns"])
        self.assertIsNone(data["hub"][0]["provisional"]["fits"])
        self.assertEqual(data["hub"][1]["provisional"]["fits"]["slim"], 0)
        for bucket in data["coverage"]["top10"]["provisional"]["extended"].values():
            self.assertEqual((bucket["rows"], bucket["known_installs"]), (1, 24063))

    def test_snapshot_coverage(self):
        budgets = dict(slim=32, full=64, extended=80)
        data = report(self.hub, budgets)
        for mode in data["coverage"]["top10"].values():
            for buckets in mode.values():
                self.assertEqual(sum(b["rows"] for b in buckets.values()), 10)
                self.assertEqual(sum(b["known_installs"] for b in buckets.values()), 94412)
        for row in data["hub"][:10]:
            self.assertIsNone(row["fits"])
            source = row["provisional"]
            if not source["windows"]:
                self.assertIsNone(source["fits"])
                continue
            free = {x for x in range(0, 1 << 20, S)
                    if any(a <= x and x + S <= b for a, b in source["windows"])
                    and not any(overlap(x, x + S, a, b) for a, b, _ in source["exclusions"])}
            for key, kib in budgets.items():
                starts = sum(all(y in free for y in range(x, x + kib * 1024, S)) for x in free)
                self.assertEqual(source["fits"][key], starts, row["id"])

    def test_conditional_cleanup_and_snapshot_totals(self):
        data = report(self.hub, dict(slim=32, full=64, extended=80),
                      previous_id="sloop", loader=(0xC2000, 0xC3000))
        for row in data["hub"][:10]:
            source = row["provisional"]
            self.assertEqual(len(source["claims"]), len(set(source["claims"])))
            self.assertIsNotNone(source["fits"])
            if row["id"] == "sloop":
                self.assertEqual(source["gaps"], [])
                hits = source["transition"]["previous_loader_hits"]
                self.assertTrue(any("conditional" in reason for _, _, reason in hits))
            if row["id"] == "amb":
                risks = source["largest"]["warnings"]
                self.assertTrue(any(r["kind"] == "provisional_old_erase" for r in risks))
        for buckets in data["coverage"]["top10"]["provisional"].values():
            self.assertEqual(buckets["candidate"]["known_installs"], 19115)
            self.assertEqual(buckets["zero_in_windows"]["rows"], 7)
            self.assertEqual(buckets["unknown"]["rows"], 0)

    def test_reviewed_starts(self):
        expected = {"frasil": [46, 38], "h1": [42, 34],
                    "niagara": [53, 45]}
        for row in self.hub[10:20]:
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
