import numpy as np
import pytest
from tools.marinas import Note, Score, TimbreParams, Performance, Renderer, render, REGISTRY
from tools.marinas.marinas_score import marinas_score


def short():
    return marinas_score(bars=1, flute=False).window(0, 3.4)


def test_deterministic_and_seeded():
    sc = short()
    a, b = render(sc, seed=98), render(sc, seed=98)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, render(sc, seed=7))


def test_window_invariance():
    sc = marinas_score(bars=2, flute=False)
    full = Renderer().components(sc)
    win = Renderer().components(sc.window(0, 3.0))
    n = int(3.0 * 44100)
    for k in full:
        assert np.allclose(full[k][0][:n], win[k][0][:n], atol=1e-9), k


def test_param_change_invalidates_only_users():
    r = Renderer(); sc = short()
    r.components(sc); m0 = r.misses
    r.components(sc); assert r.misses == m0
    r.components(sc, TimbreParams().with_values(drum__m1_ratio=1.7))
    changed = r.misses - m0
    assert changed == 1          # only skin uses drum.m1_ratio


def test_room_param_hits_all_room_components():
    r = Renderer(); sc = short(); r.components(sc); m0 = r.misses
    r.components(sc, TimbreParams().with_values(room__ir_tau=.15))
    assert r.misses - m0 == 1 + len([c for c in REGISTRY.components() if c.post == "room"])  # +1: the IR


def test_bounds_enforced():
    with pytest.raises(ValueError):
        TimbreParams().with_values(drum__m1_ratio=9)
    with pytest.raises(KeyError):
        TimbreParams().with_values(nonsense=1)


def test_roundtrip_json_and_vector():
    p = TimbreParams().with_values(drum__m1_ratio=1.7)
    q = TimbreParams.from_json(p.to_json())
    assert q == p
    names = ["drum.m1_ratio", "wood.r1"]
    assert np.allclose(p.from_vector(names, p.vector(names)).resolved(names), p.resolved(names))


@pytest.mark.parametrize("inst,pitches", [("bass", [28, 40, 55]), ("drum", [36, 45, 60]), ("woodblock", [50, 70, 90]),
                                           ("tone", [50, 60, 70]), ("flute", [60, 72, 90])])
@pytest.mark.parametrize("vel", [.02, .3, 1.0])
@pytest.mark.parametrize("dur", [.03, .5, 2.0])
def test_plays_any_pitch_dur_vel(inst, pitches, vel, dur):
    notes = tuple(Note(inst, p, .1 + .6 * i, dur, vel) for i, p in enumerate(pitches))
    y = render(Score(notes, 3.0 + dur))
    assert np.isfinite(y).all() and abs(y).max() <= 0.68 and abs(y).max() > 1e-4


def test_velocity_monotonic_all_instruments():
    for inst in ["bass", "drum", "woodblock", "tone", "flute"]:
        lo = render(Score((Note(inst, 55, .1, .3, .1),), 1.5))
        hi = render(Score((Note(inst, 55, .1, .3, .5),), 1.5))
        assert np.sqrt(np.mean(hi ** 2)) > np.sqrt(np.mean(lo ** 2)), inst


def test_performance_glide_changes_flute():
    sc = Score((Note("flute", 76, .1, 1.0, 1.0),), 2.0)
    a = render(sc); b = render(sc, perf=Performance(glide_semitones=1.0))
    assert not np.allclose(a, b)


def test_score_json_and_unconfirmed():
    sc = marinas_score(bars=1).with_confirmed(False, lambda n: n.instrument == "drum")
    assert Score.from_json(sc.to_json()) == sc
    assert len(sc.unconfirmed_spans()) == len([n for n in sc.notes if n.instrument == "drum"])
