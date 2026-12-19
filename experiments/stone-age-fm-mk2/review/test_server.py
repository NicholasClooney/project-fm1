import json
import tempfile
import unittest
from pathlib import Path

from . import make_placeholder, server


class SessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        import sys
        old = sys.argv
        sys.argv = ["x", "--data-dir", str(self.dir)]
        make_placeholder.main()
        sys.argv = old

    def tearDown(self):
        self.tmp.cleanup()

    def test_public_hides_ids_and_saves_by_id(self):
        s = server.Session(self.dir, seed=1)
        pub = json.dumps(s.public())
        self.assertNotIn("c01", pub)
        self.assertNotIn("placeholder", pub)
        slot = next(k for k, v in s.mapping.items() if v == "c01")
        s.update({"ratings": {slot: 4}, "tags": {slot: ["bright"]}})
        res = json.loads((self.dir / "results.json").read_text())
        self.assertEqual(res["by_id"]["c01"]["rating"], 4)
        self.assertEqual(res["rated"], 1)

    def test_resume_keeps_shuffle_and_ratings_all_rateable(self):
        s = server.Session(self.dir, seed=1)
        v7 = next(k for k, v in s.mapping.items() if v == "v7")
        s.update({"ratings": {"A": 5, v7: 3}})
        again = server.Session(self.dir, seed=99)
        self.assertEqual(again.mapping, s.mapping)
        self.assertEqual(again.state["ratings"][v7], 3)
        self.assertTrue(json.loads((self.dir / "results.json").read_text())["by_id"]["v7"]["reference_only"])

    def test_manifest_inside_candidates_folder(self):
        sub = self.dir / "root"
        (sub / "candidates").mkdir(parents=True)
        for p in self.dir.glob("*.wav"):
            p.rename(sub / "candidates" / p.name)
        for p in (self.dir / "candidates").glob("*"):
            p.rename(sub / "candidates" / p.name)
        (self.dir / "manifest.json").rename(sub / "candidates" / "manifest.json")
        s = server.Session(sub)
        self.assertTrue(s.files["ref"].exists())


if __name__ == "__main__":
    unittest.main()
