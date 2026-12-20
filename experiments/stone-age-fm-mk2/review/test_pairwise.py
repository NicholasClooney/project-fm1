import json
import random
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import wave
from pathlib import Path

from . import pairwise


def write_wav(path):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(22050)
        w.writeframes(b"\0\0" * 2 * 100)


def make_pool(d, n=6):
    d = Path(d)
    write_wav(d / "original.wav")
    clips = []
    for i in range(n):
        write_wav(d / f"c{i}.wav")
        clips.append({"id": f"c{i}", "file": f"c{i}.wav", "kind": "axis", "weight": 1.0})
    (d / "manifest.json").write_text(json.dumps({"window": {}, "original": {"file": "original.wav"}, "clips": clips}))


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 3
        return self.t


class BradleyTerryTest(unittest.TestCase):
    def test_fit_orders_by_wins_and_tie_is_neutral(self):
        ids = ["x", "y", "z"]
        comps = [("x", "y", "a")] * 3 + [("y", "z", "a")] * 3 + [("x", "z", "a")] * 3
        s, se = pairwise.fit_bt(ids, comps)
        self.assertGreater(s["x"], s["y"])
        self.assertGreater(s["y"], s["z"])
        self.assertAlmostEqual(sum(s.values()), 0, places=6)
        s2, _ = pairwise.fit_bt(["p", "q"], [("p", "q", "same")] * 4)
        self.assertAlmostEqual(s2["p"], s2["q"], places=6)

    def test_b_answer_counts_for_second_clip(self):
        s, _ = pairwise.fit_bt(["p", "q"], [("p", "q", "b")])
        self.assertGreater(s["q"], s["p"])

    def test_pick_prefers_close_uncertain_and_never_repeats_until_exhausted(self):
        ids = ["a", "b", "c", "d"]
        scores = {"a": 3.0, "b": 0.1, "c": 0.0, "d": -3.0}
        ses = {c: 1.0 for c in ids}
        w = {c: 1.0 for c in ids}
        a, b = pairwise.pick_pair(ids, scores, ses, {}, w, rng=random.Random(1))
        self.assertEqual({a, b}, {"b", "c"})
        asked = {}
        seen = set()
        for _ in range(6):
            p = pairwise.pick_pair(ids, scores, ses, asked, w, rng=random.Random(2))
            k = frozenset(p)
            self.assertNotIn(k, seen)
            seen.add(k)
            asked[k] = 1
        again = pairwise.pick_pair(ids, scores, ses, asked, w, rng=random.Random(2))
        self.assertIn(frozenset(again), seen)

    def test_weights_downrank_anchor_pairs(self):
        ids = ["a", "b", "c", "d"]
        scores = {c: 0.0 for c in ids}
        ses = {c: 1.0 for c in ids}
        w = {"a": 0.1, "b": 0.1, "c": 1.0, "d": 1.0}
        p = pairwise.pick_pair(ids, scores, ses, {}, w, rng=random.Random(3))
        self.assertEqual(set(p), {"c", "d"})


class SessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        make_pool(self.dir)
        self.clock = Clock()

    def tearDown(self):
        self.tmp.cleanup()

    def session(self, **kw):
        return pairwise.PairSession(self.dir, trials=4, seed=1, clock=self.clock, **kw)

    def test_flow_saves_every_answer_and_finishes(self):
        s = self.session()
        for i in range(4):
            t = s.trial()
            self.assertEqual(t["n"], i)
            s.answer({"n": i, "choice": "a"})
            self.assertEqual(len(json.loads((self.dir / "results.json").read_text())["answers"]), i + 1)
        self.assertIsNone(s.trial())
        res = json.loads((self.dir / "results.json").read_text())
        self.assertEqual(res["done"], 4)
        self.assertEqual(len(res["ranking"]), 6)
        pairs = {frozenset((a["a"], a["b"])) for a in res["answers"]}
        self.assertEqual(len(pairs), 4)

    def test_public_state_hides_ids_kinds_and_files(self):
        s = self.session()
        text = json.dumps(s.state())
        for secret in ("c0", "axis", ".wav", "weight"):
            self.assertNotIn(secret, text)

    def test_stale_and_bad_answers_rejected_undo_and_resume(self):
        s = self.session()
        s.trial()
        with self.assertRaises(ValueError):
            s.answer({"n": 5, "choice": "a"})
        with self.assertRaises(ValueError):
            s.answer({"n": 0, "choice": "maybe"})
        s.answer({"n": 0, "choice": "same"})
        s.trial()
        s.answer({"n": 1, "choice": "b"})
        again = self.session()
        self.assertEqual(len(again.answers), 2)
        self.assertEqual(again.codes, s.codes)
        again.answer({"choice": "undo"})
        self.assertEqual(len(again.answers), 1)
        self.assertEqual(again.trial()["n"], 1)

    def test_new_renames_old_results(self):
        s = self.session()
        s.trial()
        s.answer({"n": 0, "choice": "a"})
        self.session(new=True)
        self.assertEqual(len(list(self.dir.glob("results.*.json"))), 1)
        self.assertFalse((self.dir / "results.json").exists())

    def test_ranking_follows_answers(self):
        s = self.session()
        s.answers = [{"a": "c0", "b": f"c{i}", "choice": "a", "t": 0} for i in range(1, 4)]
        self.assertEqual(s.ranking()[0]["code"], s.codes["c0"])

    def test_http_flow(self):
        srv = pairwise.make_server(self.session())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        try:
            st = json.load(urllib.request.urlopen(base + "/api/state"))
            self.assertEqual(st["total"], 4)
            self.assertEqual(urllib.request.urlopen(base + "/audio/orig").headers["Content-Type"], "audio/wav")
            self.assertEqual(urllib.request.urlopen(base + st["clips"][0]["url"]).status, 200)
            req = urllib.request.Request(base + "/api/answer", data=json.dumps({"n": 0, "choice": "b"}).encode(), method="POST")
            self.assertEqual(json.load(urllib.request.urlopen(req))["done"], 1)
            bad = urllib.request.Request(base + "/api/answer", data=b"[1]", method="POST")
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(bad)
            self.assertEqual(cm.exception.code, 400)
        finally:
            srv.shutdown()

    def test_page_files(self):
        here = Path(__file__).parent
        html, js = (here / "pairwise.html").read_text(), (here / "pairwise.js").read_text()
        for el in ('id="orig"', 'id="pa"', 'id="pb"', 'id="same"', 'id="undo"'):
            self.assertIn(el, html)
        self.assertIn("decodeAudioData", js)


if __name__ == "__main__":
    unittest.main()
