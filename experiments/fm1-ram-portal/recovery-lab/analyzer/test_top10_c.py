"""Independent sector accounting for the three pinned source reviews."""

import unittest

from gap_inputs import AUDIT_CLAIMS, PINS
from top10_c import EVIDENCE


class PlacementEvidence(unittest.TestCase):
    def test_review_identity_and_provenance(self):
        self.assertEqual(set(EVIDENCE), {"amb", "mutable", "x0x"})
        for key, review in EVIDENCE.items():
            with self.subTest(key=key):
                self.assertTrue(review["unknowns"])
                self.assertTrue(set(AUDIT_CLAIMS[key]) <= set(review["claims"]))
                self.assertIn(PINS[key][2], review["refs"])
                for ref in review["refs"]:
                    self.assertRegex(ref, r"^https://github\.com/[^/]+/[^/]+/blob/[a-f0-9]{40}/.+#L\d+-L\d+$")

    def test_full_vm_after_conditional_erases(self):
        # Enumerate sectors independently of the placement solver.
        expected = {
            "amb": set(range(0x97, 0xDC)) | {0xDE, 0xDF},
            "mutable": {0x97} | set(range(0xC2, 0xDA)) | {0xDE, 0xDF},
            "x0x": set(),
        }
        for key, review in EVIDENCE.items():
            with self.subTest(key=key):
                self.assertEqual(review["windows"], [(0x93000, 0xE9000)])
                remaining = set(range(0x93, 0xE9))
                for start, end, reason in review["claims"]:
                    self.assertTrue(0 <= start < end <= 0x100000 and reason)
                    remaining.difference_update(range(start // 4096, (end + 4095) // 4096))
                self.assertEqual(remaining, expected[key])

    def test_runtime_objects_independent_of_loader_scan(self):
        for key, review in EVIDENCE.items():
            writes = set()
            for start, end, reason in review["claims"]:
                if reason.startswith("write:"):
                    writes.update(range(start // 4096, end // 4096))
            pairs = {0xFC, 0xDC}
            if key == "mutable":
                pairs.update(range(0x98, 0xC2, 2))
                pairs.add(0xDA)
            if key == "x0x":
                pairs.update({0x97, 0x99, 0x9B, 0x9D, 0xDE})
            self.assertEqual(writes, pairs | {s + 1 for s in pairs}, key)
