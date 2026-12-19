"""Offline checks for the blind-listening server and loudness matching (no browser)."""
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loudness  # noqa: E402
import server  # noqa: E402

RATE = 22050


def tone(amp, hz=440, seconds=1.0):
    t = np.arange(int(RATE * seconds)) / RATE
    return (amp * np.sin(2 * np.pi * hz * t) * 32767).astype(np.int16)


class BlindTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        amps = {"reference": 0.5, "c1": 0.5, "c2": 0.1, "c3": 0.25, "c4": 0.05}
        for name, amp in amps.items():
            wavfile.write(self.dir / f"{name}.wav", RATE, tone(amp))
        manifest = {"reference": {"file": "reference.wav"},
                    "candidates": [{"id": f"secret-{n}", "file": f"{n}.wav"} for n in ("c1", "c2", "c3", "c4")]}
        (self.dir / "manifest.json").write_text(json.dumps(manifest))

    def start(self, **kw):
        session = server.Session(self.dir / "manifest.json", **kw)
        httpd = server.make_server(session)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        return session, f"http://127.0.0.1:{httpd.server_port}"

    def get(self, base, path):
        with urllib.request.urlopen(base + path) as r:
            return r.read()

    def post(self, base, body):
        req = urllib.request.Request(base + "/api/results", json.dumps(body).encode(), method="POST")
        return urllib.request.urlopen(req)

    def test_gains_match_loudness(self):
        _, base = self.start(seed=1)
        pub = json.loads(self.get(base, "/api/session"))
        # the quiet candidates get more gain than the loud reference
        gains = sorted(s["gain_db"] for s in pub["slots"])
        self.assertAlmostEqual(gains[0], pub["reference"]["gain_db"], delta=0.1)
        self.assertGreater(gains[-1], gains[0] + 10)
        for n, amp in (("c2", 0.1), ("c4", 0.05)):
            x, rate = loudness.read_wav(self.dir / f"{n}.wav")
            matched = loudness.lufs(x * 10 ** (loudness.gain_db_for(self.dir / f"{n}.wav") / 20), rate)
            self.assertAlmostEqual(matched, loudness.TARGET_LUFS, delta=0.1)

    def test_page_hides_identity_and_shuffles_per_session(self):
        session, base = self.start(seed=1)
        text = self.get(base, "/api/session").decode()
        self.assertNotIn("secret", text)
        self.assertNotIn("c1.wav", text)
        self.assertEqual(sorted(session.data["mapping"].values()), [f"secret-c{i}" for i in range(1, 5)])
        other = server.Session(self.dir / "manifest.json", seed=2, new=True, clock=lambda: 1e9)
        self.assertNotEqual(session.data["mapping"], other.data["mapping"])

    def test_audio_and_page_served(self):
        _, base = self.start(seed=1)
        self.assertIn(b"<title>Blind listening", self.get(base, "/"))
        for slot in "ABCD":
            self.assertEqual(self.get(base, f"/audio/{slot}")[:4], b"RIFF")
        self.assertEqual(self.get(base, "/audio/ref")[:4], b"RIFF")
        with self.assertRaises(urllib.error.HTTPError):
            self.get(base, "/audio/E")

    def test_results_persist_next_to_manifest_and_resume(self):
        session, base = self.start(seed=1)
        self.post(base, {"ratings": {"A": 4, "B": 2}, "ranking": ["B", "A"], "notes": "hm", "complete": True})
        saved = json.loads(session.path.read_text())
        self.assertEqual(session.path.parent, self.dir)
        self.assertEqual(saved["ranking"], ["B", "A"])
        self.assertEqual(saved["ratings"], {"A": 4, "B": 2})
        self.assertTrue(saved["complete"])
        self.assertEqual(saved["mapping"], session.data["mapping"])
        again = server.Session(self.dir / "manifest.json", seed=99)
        self.assertEqual(again.data["mapping"], session.data["mapping"])

    def test_rejects_repeated_rank(self):
        _, base = self.start(seed=1)
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.post(base, {"ranking": ["A", "A"]})
        self.assertEqual(cm.exception.code, 400)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_page_script_parses(self):
        subprocess.run(["node", "--check", str(HERE / "app.js")], check=True)


if __name__ == "__main__":
    unittest.main()
