import numpy as np
from tools.marinas.autoscore import autoscore


def test_bass_notes_found_and_pitched():
    sr = 22050
    t = np.arange(sr * 3) / sr
    x = np.zeros_like(t)
    for k, f in enumerate((55.0, 82.4, 110.0)):
        m = (t >= k) & (t < k + 0.8)
        x[m] = np.sin(2 * np.pi * f * t[m]) * np.exp(-3 * (t[m] - k))
    s = autoscore(x, sr, "bass-sub")
    got = [round(n.pitch) for n in s.notes if n.confirmed]
    assert {33, 40, 45} <= set(got)
