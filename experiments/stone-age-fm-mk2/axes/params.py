"""Search space of the per-axis search: the layer voice (candidates.search.SPACE) plus the space and level knobs.

rt60, wet   FM1 hall reverb (the FM1 reverb CCs; no pre-delay, no tail shelf)
pan, width  layer pan and reverb width (stereo; FM1 has pan CC, width is a render choice, unverified on hardware)
gain_db     level of the layer after the reverb, in dB
"""
import numpy as np

from candidates import search as s
from .stereo import stereo_space

EXTRA = {"rt60": (0.3, 4.0, "f", 2.5), "wet": (0.0, 1.2, "f", 0.9), "gain_db": (-12.0, 12.0, "f", 0.0),
         "pan": (-1.0, 1.0, "f", 0.0), "width": (0.0, 1.0, "f", 0.5)}


def split(p):
    voice = {k: p[k] for k in s.SPACE}
    return voice, {k: p[k] for k in EXTRA}


def clip(p):
    q = s.clip({k: p[k] for k in s.SPACE})
    for k, (lo, hi, _, _) in EXTRA.items():
        q[k] = round(float(min(hi, max(lo, p[k]))), 3)
    return q


def key(p):
    return s.key(p)


def with_extras(voice, rt60=2.5, wet=0.9, gain_db=0.0, pan=0.0, width=0.5):
    return clip({**voice, "rt60": rt60, "wet": wet, "gain_db": gain_db, "pan": pan, "width": width})


def random_point(rng):
    q = {k: rng.uniform(lo, hi) for k, (lo, hi, _, _) in {**s.SPACE, **EXTRA}.items()}
    return clip(q)


def mutate(parent, rng, sigma):
    q = s.mutate({k: parent[k] for k in s.SPACE}, rng, sigma)
    for k, (lo, hi, _, _) in EXTRA.items():
        q[k] = parent[k] + (rng.normal() * sigma * (hi - lo) if rng.random() < 0.5 else 0.0)
    return clip(q)


def heard(renderer, p, notes):
    """The layer as the listener hears it: voice, panned dry plus stereo hall reverb, gain. Shape (2, n)."""
    voice, ex = split(p)
    dry = renderer.layer(voice, notes)
    out = stereo_space(dry, ex["rt60"], ex["wet"], ex["width"], ex["pan"])
    return out * 10 ** (ex["gain_db"] / 20)


def from_vced(data):
    """Search parameters approximated from a 155-byte DX7 VCED voice (inverse of candidates.search.make_voice).

    The search varies level, coarse ratio, detune, feedback and the envelope of one shared shape, so
    other voices land on the nearest point of that space; this is a seed, not a copy."""
    p = s.base_params()
    for i in range(6):
        o = i * 21
        p[f"lvl{i}"], p[f"coarse{i}"] = data[o + 16], min(8, data[o + 18])
    p["detune"] = float(np.mean([(data[i * 21 + 20] - 7) * (1 if i % 2 == 0 else -1) for i in range(6)]))
    p.update(feedback=data[135], sustain=int(np.mean([data[i * 21 + 5] for i in range(6)])),
             decay_rate=int(np.mean([data[i * 21 + 1] for i in range(6)])),
             release=int(np.mean([data[i * 21 + 3] for i in range(6)])))
    return s.clip(p)
