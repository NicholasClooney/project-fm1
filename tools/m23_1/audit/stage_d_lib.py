"""Shared rollback helpers (used by stage D and E)."""
from render_sets import *
from marinas_lab.registry import REGISTRY
specs = REGISTRY.specs(); groups = REGISTRY.groups()
comp_names = {i.name: list(i.components) for i in REGISTRY.instruments.values()}

def swap(p_from, p_to, inst, grp):
    """Return p_from with group `grp` taken from p_to, restricted to the names p_from carries for this instrument."""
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

