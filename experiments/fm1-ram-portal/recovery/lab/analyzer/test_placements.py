import unittest

import placements as pl

S = 4096


class Placements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = pl.build(generated="2026-01-01T00:00:00Z")
        cls.by_name = {v["name"]: v for v in cls.data["versions"]}

    def test_schema_and_sizes(self):
        d = self.data
        self.assertEqual(d["schema"], 1)
        self.assertEqual(d["sizes"]["packed"]["sectors"], 14)
        self.assertEqual(d["sizes"]["unpacked"], dict(bytes=126976, sectors=31))
        self.assertEqual(len({v["sha256"] for v in d["versions"]}), len(d["versions"]))

    def test_every_slot_is_aligned_and_in_the_vm(self):
        for v in self.data["versions"]:
            for key in ("packed", "unpacked"):
                p = v[key]
                if p["status"] == "ok":
                    start = int(p["slot"], 16)
                    self.assertEqual(start % S, 0)
                    self.assertTrue(0x93000 <= start and start + p["sectors"] * S <= 0xE0000)
                else:
                    self.assertIsNone(p["slot"])
                    self.assertTrue(p["reason"])

    def test_only_reviewed_versions_get_slots(self):
        reviewed = [v for v in self.data["versions"] if v["reviewed"]]
        self.assertEqual(len(reviewed), 11)  # Top 10 + Sleep 3
        for v in self.data["versions"]:
            if not v["reviewed"]:
                self.assertEqual(v["packed"]["status"], "unsupported")
                self.assertTrue(v["unpacked"]["reason"].startswith("needs review"))

    def test_known_slots(self):
        sleep3 = self.by_name["Tidepool Sleep 3"]
        self.assertEqual((sleep3["packed"]["slot"], sleep3["unpacked"]["slot"]),
                         ("0x000CE000", "0x000BD000"))
        mutable = self.by_name["Mutable Dreams"]
        self.assertEqual(mutable["packed"]["slot"], "0x000CC000")
        self.assertEqual(mutable["unpacked"]["status"], "unsupported")
        self.assertEqual(self.by_name["SLOOP"]["packed"]["status"], "unsupported")

    def test_additive_fields(self):
        self.assertEqual(set(self.data["notices"]), {"occupies", "overwrites", "risk", "reinstall"})
        s3 = self.by_name["Tidepool Sleep 3"]["packed"]
        self.assertEqual((s3["kib"], s3["range"], s3["overwrites"], s3["next_to"]),
                         (56, "0xCE000-0xDBFFF", "nothing (reviewed free space)",
                          "Sleep 3 panel presets"))
        self.assertNotIn("affects", s3)
        bad = self.by_name["SLOOP"]["unpacked"]
        self.assertEqual((bad["kib"], bad["range"], bad["overwrites"], bad["next_to"]), (124, None, None, None))

    def test_new_hash_in_catalog_needs_review(self):
        catalog = {"firmwares": [dict(id="new", name="NEW", version="9", sha256="ab" * 32)]}
        data = pl.build(catalog, "x")
        new = [v for v in data["versions"] if v["sha256"] == "ab" * 32][0]
        self.assertFalse(new["reviewed"])
        self.assertIn("new hash", new["packed"]["reason"])
        self.assertEqual(len(data["versions"]), len(self.data["versions"]) + 1)


if __name__ == "__main__":
    unittest.main()
