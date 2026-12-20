import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from candidates import build as b
from . import targets as tg


def note_wav(path, f0, harmonics):
    t = np.arange(int(0.6 * b.SR)) / b.SR
    x = sum(np.sin(2 * np.pi * f0 * h * t) / h for h in harmonics) * 0.5
    wavfile.write(path, b.SR, np.stack([x, x], 1).astype(np.float32))
    return x


class TargetsTest(unittest.TestCase):
    def folder(self):
        d = tempfile.mkdtemp()
        note_wav(Path(d) / "note60.wav", 261.63, (1, 2, 3, 4))
        note_wav(Path(d) / "note64.wav", 329.63, (1, 2, 3, 4))
        (Path(d) / "index.json").write_text(json.dumps(dict(notes={"60": dict(grade="good"), "64": dict(grade="weak"),
                                                                    "66": dict(grade="none")})))
        return d

    def fake_render(self, harmonics):
        def render(voice, pitch):
            t = np.arange(b.N) / b.SR
            f0 = 440 * 2 ** ((pitch - 69) / 12)
            return sum(np.sin(2 * np.pi * f0 * h * t) / h for h in harmonics) * (t > tg.ONSET_S)
        return render

    def test_pitches_follow_grade(self):
        d = self.folder()
        self.assertEqual(tg.pitches(d), [60])
        self.assertEqual(tg.pitches(d, tg.GRADES), [60, 64])

    def test_same_timbre_is_close_and_different_is_far(self):
        d = self.folder()
        same = tg.timbre_distance({}, d, render=self.fake_render((1, 2, 3, 4)))
        thin = tg.timbre_distance({}, d, render=self.fake_render((1,)))
        self.assertLess(same["distance"], 2.0)
        self.assertGreater(thin["distance"], same["distance"] + 3)

    def test_provenance_names_folder_grades_and_pitches(self):
        d = self.folder()
        r = tg.timbre_distance({}, d, grades=tg.GRADES, render=self.fake_render((1, 2, 3, 4)))
        self.assertEqual(r["provenance"]["pitches"], [60, 64])
        self.assertEqual(r["provenance"]["folder"], d)


if __name__ == "__main__":
    unittest.main()
