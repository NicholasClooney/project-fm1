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

    def test_resume_keeps_shuffle_and_ratings_and_ignores_reference_only(self):
        s = server.Session(self.dir, seed=1)
        v7 = next(k for k, v in s.mapping.items() if v == "v7")
        s.update({"ratings": {"A": 5, v7: 3}})
        again = server.Session(self.dir, seed=99)
        self.assertEqual(again.mapping, s.mapping)
        self.assertEqual(again.state["ratings"].get(v7), None)


if __name__ == "__main__":
    unittest.main()
