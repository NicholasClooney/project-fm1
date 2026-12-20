import unittest

from gap_inputs import PINS
from top10_a import EVIDENCE


class Top10ATests(unittest.TestCase):
    def test_pinned_sources_and_bounds(self):
        self.assertEqual(set(EVIDENCE), {"sloop", "skiff", "felucca"})
        for key, row in EVIDENCE.items():
            self.assertEqual(row["windows"], [(0x93000, 0xE9000)])
            self.assertTrue(row["unknowns"])
            self.assertIn(PINS[key][2], row["refs"])
            for ref in row["refs"]:
                self.assertRegex(ref, r"/blob/[0-9a-f]{40}/.+#L\d+(-L\d+)?$")
                if "/felucca-bsp/" in ref:
                    self.assertEqual(key, "felucca")
                else:
                    self.assertTrue(ref.startswith(PINS[key][2].split("/firmware/")[0] + "/"))
            for lo, hi, reason in row["claims"]:
                self.assertTrue(0 <= lo < hi <= 0x100000 and reason)
                self.assertEqual((lo | hi) % 4096, 0)

    def test_store_and_conditional_cleanup_are_distinct(self):
        for key, row in EVIDENCE.items():
            def sectors(conditional):
                return {s for a, b, why in row["claims"]
                        if why.startswith("erase: conditional") == conditional
                        for s in range(a, b, 4096) if 0x93000 <= s < 0xE9000}

            end = 0xE8000 if key == "felucca" else 0xE9000
            self.assertEqual(sectors(False), set(range(0x97000, end, 4096)))
            scan = set(range(0x93000, 0xE9000, 4096))
            if key != "sloop":
                scan.difference_update(range(0x97000, 0xE0000, 4096))
            self.assertEqual(sectors(True), scan)

    def test_cross_partition_and_boot_writes(self):
        for key, start, end, label in [
            ("sloop", 0xE7000, 0xFB000, "sample 4"),
            ("skiff", 0xEA000, 0xFC000, "USR restore"),
            ("skiff", 0xE7000, 0xE9000, "SKB1"),
            ("felucca", 0xE7000, 0xE8000, "boot"),
        ]:
            self.assertTrue(any((a, b) == (start, end) and label in reason
                                for a, b, reason in EVIDENCE[key]["claims"]))
