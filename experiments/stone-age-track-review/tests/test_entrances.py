"""Entrance marks on a made-up recording, and the user's answers to them.

    scratch/venv/bin/python -I -m unittest discover -s tests -p 'test_*.py'

Needs numpy; skipped without it. The recording is synthetic: no game audio.
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
try:
    import numpy as np
    import entrances
except ImportError:  # the queue itself needs no numpy
    np = None
import queue_server  # noqa: E402

RATE = 22050


def recording():
    """12 s: a drum loop throughout, a 1 kHz tone from 4 s, hiss above 6 kHz from 8 s."""
    rng = np.random.default_rng(7)
    t = np.arange(12 * RATE) / RATE
    out = np.zeros(len(t))
    for beat in np.arange(0, 12, 0.5):  # the same low drum every half second
        since = t - beat
        out += np.where(since >= 0, np.sin(2 * np.pi * 90 * since) * np.exp(-since * 18), 0) * 0.5
    out += np.where(t >= 4, np.sin(2 * np.pi * 1000 * t), 0) * 0.1
    hiss = np.fft.rfft(rng.standard_normal(len(t)))
    hiss[np.fft.rfftfreq(len(t), 1 / RATE) < 6000] = 0
    out += np.where(t >= 8, np.fft.irfft(hiss, n=len(t)), 0) * 0.05
    return out + rng.standard_normal(len(t)) * 0.0005


@unittest.skipIf(np is None, "numpy is not installed")
class EntranceMarks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.wav = self.dir / "song.wav"
        entrances.write_wav(self.wav, recording(), RATE)

    def test_each_new_sound_gets_one_mark_and_repeats_get_none(self):
        marks = entrances.detect(*entrances.read_wav(self.wav))
        self.assertEqual(len(marks), 3, marks)
        for mark, seconds in zip(marks, (0.0, 4.0, 8.0)):
            self.assertAlmostEqual(mark["seconds"], seconds, delta=0.15)
        self.assertTrue(any(lo <= 1000 < hi for lo, hi in marks[1]["bands"]))  # the band the tone is in
        self.assertTrue(all(500 < lo and hi < 2000 for lo, hi in marks[1]["bands"]))  # and nothing far from it
        self.assertTrue(all(lo >= 5000 for lo, hi in marks[2]["bands"]))

    def test_the_user_confirms_marks_with_buttons(self):
        data, verdicts = self.dir / "queue", self.dir / "verdicts.jsonl"
        built = entrances.build(self.wav, "song", data, bar_seconds=3.0, mission="M99")
        self.assertEqual([(e["id"], e["bar"]) for e in built["entrances"]], [("e01", 1), ("e02", 2), ("e03", 3)])
        server = queue_server.make_server(site=ROOT / "site", data=data, verdicts=verdicts, port=0,
                                          now=lambda: 1798185600)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def post(payload):
            request = urllib.request.Request(base + "/api/verdict", data=json.dumps(payload).encode())
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    return response.status
            except urllib.error.HTTPError as error:
                return error.code

        def state():
            with urllib.request.urlopen(base + "/api/queue", timeout=10) as response:
                return json.loads(response.read())["entrances"]["song"]

        track = state()
        self.assertEqual((track["duration"], track["audio"]), (12.0, "track.wav"))
        for entrance in track["entrances"]:  # the timeline's clips are there to play
            for clip in (entrance["clip"], entrance["band_clip"], track["audio"]):
                with urllib.request.urlopen(f"{base}/queue-data/entrances/song/{clip}", timeout=10) as response:
                    self.assertEqual(response.headers["Content-Type"], "audio/x-wav")
        self.assertEqual(post({"target": "song/e01", "verdict": "new", "name": "drum"}), 200)
        self.assertEqual(post({"target": "song/e02", "verdict": "new", "name": "whistle", "note": "很清楚"}), 200)
        self.assertEqual(post({"target": "song/e03", "verdict": "same-as", "same_as": "e01"}), 200)
        for bad in ({"target": "song/e01", "verdict": "same-as", "same_as": "e02"},  # not earlier
                    {"target": "song/e02", "verdict": "same-as"}, {"target": "song/e09", "verdict": "new"},
                    {"target": "song/e02", "verdict": "A"}):
            self.assertEqual(post(bad), 400, bad)
        answers = [(e["verdict"]["verdict"], e["verdict"].get("name"), e["verdict"].get("same_as"))
                   for e in state()["entrances"]]
        self.assertEqual(answers, [("new", "drum", None), ("new", "whistle", None), ("same-as", "", "e01")])
        stored = [json.loads(line) for line in verdicts.read_text(encoding="utf-8").splitlines()]
        self.assertEqual((stored[1]["track"], stored[1]["mission"], stored[1]["note"]), ("song", "M99", "很清楚"))
        self.assertAlmostEqual(stored[1]["seconds"], 4.0, delta=0.15)

    def test_comparing_with_known_entrances_counts_hits_misses_and_extras(self):
        marks = [{"seconds": s} for s in (0.0, 2.2, 7.0, 9.9)]
        rows, extra = entrances.compare(marks, [("drums", 0.0), ("triangle", 2.16), ("lead", 9.79), ("voice", 49.0)])
        self.assertEqual([row["found"] for row in rows], [0.0, 2.2, 9.9, None])
        self.assertEqual(extra, [7.0])


if __name__ == "__main__":
    unittest.main()
