"""Shared rollback helpers (used by stage D and E)."""
from functools import lru_cache
from .render_sets import *


@lru_cache(None)
def registry():
    """(specs, groups, comp_names) of the lab registry."""
    reg = lab("registry").REGISTRY
    return reg.specs(), reg.groups(), {i.name: list(i.components) for i in reg.instruments.values()}


def swap(p_from, p_to, inst, grp):
    """Return p_from with group `grp` taken from p_to, restricted to the names p_from carries for this instrument."""
    specs, groups, comp_names = registry()
    TimbreParams = lab("params").TimbreParams
    v = dict(p_from.values); g = dict(p_from.gains)
    if grp == "gains":
        for c in comp_names[inst]:
            for k in c.gain_names:
                if k in p_to.gains: g[k] = p_to.gains[k]
    else:
        for n in groups.get(grp, []):
            if n in v:
                v[n] = p_to.values.get(n, specs[n].default)
    return TimbreParams(v, g)

def inst_render(inst, variants, target, seed=98):
    y = sum(w * stem(inst, v, seed) for (n, w), v in zip(USE[inst], variants))
    return y * target / rms(y)

