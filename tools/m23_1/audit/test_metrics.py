"""Behaviour tests for the audit descriptors. Skipped when the lab export is absent (see the audit doc)."""
import sys
from pathlib import Path
import numpy as np
import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
try:
    import common  # noqa: F401
    import marinas_lab  # noqa: F401
except ImportError:
    pytest.skip("lab export missing", allow_module_level=True)
import metrics as M  # noqa: E402

SR = 44100


def sine(db, f=1000, s=3):
    t = np.arange(SR * s) / SR
    return 10 ** (db / 20) * np.sin(2 * np.pi * f * t)


def test_lufs_tracks_gain_one_for_one():
    assert M.lufs(sine(-6)) - M.lufs(sine(-12)) == pytest.approx(6.0, abs=0.05)


def test_full_scale_1khz_sine_is_about_minus_3_lufs():
    assert M.lufs(sine(0)) == pytest.approx(-3.0, abs=0.2)


def test_crest_of_sine_is_3_db():
    assert M.clip_stats(sine(-10))["crest_db"] == pytest.approx(3.0, abs=0.1)


def test_band_db_puts_a_100hz_tone_in_the_sub_band():
    b = M.band_db(sine(-10, f=100))
    assert max(b, key=b.get) == "sub<120"
