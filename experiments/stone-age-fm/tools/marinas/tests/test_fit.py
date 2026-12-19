import numpy as np
from tools.marinas import Renderer, TimbreParams, render
from tools.marinas.fit import InnerFit, fit_round, fmetric, seg_samples, MultiInner
from tools.marinas.marinas_score import marinas_score


def _ref_and_inner(**kw):
    sc = marinas_score(bars=2, flute=False)
    ref = render(sc, TimbreParams().with_values(drum__m1_ratio=1.7), seed=5)  # known target, different seed
    return sc, ref, InnerFit(ref, sc, **kw)


def test_inner_fit_runs_and_is_deterministic():
    sc, ref, inn = _ref_and_inner()
    a = inn.fit(TimbreParams())
    b = inn.fit(TimbreParams())
    assert a[1] == b[1] and a[0].gains == b[0].gains
    assert all(.27 - 1e-9 <= g <= 2.35 + 1e-9 for g in a[0].gains.values())


def test_fit_round_resumable_and_seeded():
    sc, ref, inn = _ref_and_inner()
    names = ["drum.m1_ratio", "drum.m2_ratio"]
    s1 = fit_round(None, inn, seed=1, names=names, max_candidates=4, budget_s=60)
    s2 = fit_round(s1, inn, seed=1, names=names, max_candidates=4, budget_s=60)
    s2b = fit_round(s1, inn, seed=1, names=names, max_candidates=4, budget_s=60)
    assert s2["candidates"] == s2b["candidates"]
    assert s2["round"] == 2 and s2["candidates"][0]["loss"] <= s1["candidates"][0]["loss"]


def test_unconfirmed_weight_changes_fit():
    sc = marinas_score(bars=2, flute=False)
    ref = render(sc, seed=5)
    a = InnerFit(ref, sc).fit(TimbreParams())[1]
    sc2 = sc.with_confirmed(False, lambda n: n.instrument == "drum")
    b = InnerFit(ref, sc2).fit(TimbreParams())[1]
    assert a != b
