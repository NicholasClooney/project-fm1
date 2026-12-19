import wave
import numpy as np
from tools.marinas import excerpts as ex


def _write(path, x, sr=44100):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def test_prefers_isolated_window(tmp_path):
    sr, dur = 44100, 20
    t = np.arange(sr * dur) / sr
    bass = 0.3 * np.sin(2 * np.pi * 110 * t)
    rng = np.random.default_rng(0)
    drums = np.zeros_like(t)
    drums[: sr * 10] = 0.3 * rng.standard_normal(sr * 10) * (np.sin(2 * np.pi * 4 * t[: sr * 10]) > 0)
    d = tmp_path / "trk"; d.mkdir()
    _write(d / "bass.wav", bass); _write(d / "drums.wav", drums)
    xs = ex.analyze_track(d)
    best = max((e for e in xs if e.stem == "bass"), key=lambda e: e.clean)
    assert best.t0 >= 9.9         # bass is cleanest once the drums stop
    assert best.isolation > 0.9


def test_select_limits_per_track(tmp_path):
    xs = [ex.Excerpt("a", "bass", "bass-sub", t, 4, .9, 1, 0, .9 - t / 100, {}) for t in (0, 1, 8, 16)]
    sel = ex.select(xs, per_class=5, per_track=2)
    assert len(sel["bass-sub"]) == 2 and abs(sel["bass-sub"][0].t0 - sel["bass-sub"][1].t0) >= 4
