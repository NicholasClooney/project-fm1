import unittest

from gap_inputs import AUDIT_CLAIMS, PINS
from gaps import subtract, union
from top10_b import EVIDENCE


class SourceScreens(unittest.TestCase):
    def test_identity_and_prior_claims(self):
        self.assertEqual(set(EVIDENCE), {"jiant", "fmini", "obervave", "coralflower"})
        for key, row in EVIDENCE.items():
            with self.subTest(key=key):
                root = PINS[key][2].split("/firmware/")[0] + "/"
                self.assertTrue(row["unknowns"])
                self.assertTrue(row["refs"])
                for ref in row["refs"]:
                    self.assertTrue(ref.startswith(root), ref)
                    self.assertRegex(ref, r"#L\d+(-L\d+)?$")
                for claim in AUDIT_CLAIMS[key]:
                    self.assertIn(claim, row["claims"])

    def test_vm_after_conditional_record_erases(self):
        expected = {
            "jiant": [(0xDA000, 0xDC000)],
            "fmini": [(0xBA000, 0xDC000)],
            "obervave": [],
            "coralflower": [],
        }
        for key, row in EVIDENCE.items():
            with self.subTest(key=key):
                self.assertEqual(row["windows"], [(0x93000, 0xE9000)])
                blocks = union((a, b) for a, b, _ in row["claims"])
                self.assertEqual(list(subtract(row["windows"], blocks)), expected[key])
                erases = union((a, b) for a, b, reason in row["claims"]
                               if reason.startswith("erase:"))
                self.assertEqual(list(subtract(row["windows"], erases)),
                                 [(0x97000, 0xE0000)] if expected[key] else [])

    def test_writes_under_record_scan(self):
        for key, interval in (("jiant", (0xE7000, 0xE8000)),
                              ("fmini", (0, 0xA9000)),
                              ("obervave", (0x99000, 0xB9000)),
                              ("coralflower", (0xA0000, 0xA4000))):
            self.assertIn(interval, [(a, b) for a, b, name in EVIDENCE[key]["claims"]
                                     if not name.startswith("erase:")])
