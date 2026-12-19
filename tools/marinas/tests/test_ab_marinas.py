import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from tools.marinas import ab_marinas

SR = 44100


def wav(path, f):
    t = np.arange(2 * SR) / SR
    wavfile.write(str(path), SR, (0.3 * np.sin(2 * np.pi * f * t) * 32767).astype(np.int16))


class AbMarinasTests(unittest.TestCase):
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for n, f in (("ref", 440), ("f", 440), ("g", 450)):
                wav(d / f"{n}.wav", f)
            ab_marinas.main(["--out", str(d / "p"), "--cand", f"F={d/'f.wav'}", "--cand", f"G={d/'g.wav'}",
                             "--ref", str(d / "ref.wav"), "--segment", "0:1", "--segment", "1:2"])
            self.assertTrue((d / "p" / "index.html").exists())
            sc = json.loads((d / "p-scores.json").read_text())
            self.assertEqual(len(sc), 2)
            self.assertLess(sc["seg1[0.0:1.0]"]["F"]["pitch_traj"], sc["seg1[0.0:1.0]"]["G"]["pitch_traj"])
            self.assertNotIn("scores", (d / "p" / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()
