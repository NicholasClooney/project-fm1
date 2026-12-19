"""Render G and the 'latest' ensemble per instrument, and hybrids (swap one instrument)."""
from functools import lru_cache
from .common import *


@lru_cache(None)
def renderer():
    return lab("render").Renderer(cache_size=4096)


@lru_cache(None)
def score():
    return lab("marinas_score").marinas_score()


def stem(inst, params, seed=98):
    sub = score().for_instrument(inst)
    return renderer().render(sub, params, None, seed)


def g_stems(i=1):
    gp, seed = g_params(i)
    return {k: stem(k, gp, seed) for k in INSTS}, gp, seed


def latest_stem(inst, pr, target_rms, seed=98):
    y = sum(w * stem(inst, pr[n], seed) for n, w in USE[inst])
    return y * target_rms / rms(y)


def latest_stems(gs, pr, seed=98):
    return {k: latest_stem(k, pr, rms(gs[k]), seed) for k in INSTS}


def mix(stems, n=None, ref=None):
    n = n or max(len(v) for v in stems.values())
    m = np.zeros(n)
    for v in stems.values():
        m[:len(v)] += v[:n]
    return m


def to_ref(m, ref):
    """marinas_latest convention: truncate and match the reference RMS."""
    n = min(len(m), len(ref))
    return m[:n] * rms(ref[:n]) / rms(m[:n])
