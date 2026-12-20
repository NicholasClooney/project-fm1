"""The damage grid: axes, variants, physical levels and the clip id.

A clip is (source, axis, variant, level index, seed). Severity is the 1-based level index over the
number of levels, so 1/6 to 1 on every axis; an undamaged clip has severity 0.
"""
import hashlib
from dataclasses import dataclass

import numpy as np

from . import ops

# axis -> (operator, variants, physical levels from mild to severe, unit)
AXES = {
    "wrong_notes": (ops.wrong_notes, ("shift", "swap"), (1, 2, 4, 8, 16, 32), "notes"),
    "muddy": (ops.muddy, ("eq",), (2, 4, 6, 9, 12, 15), "dB at 200-350 Hz"),
    "harsh": (ops.harsh, ("eq", "excite"), (2, 4, 6, 9, 12, 15), "dB"),
    "thin": (ops.thin, ("lowcut", "narrow"), (100, 160, 250, 400, 600, 900), "Hz cut"),
    "dry": (ops.dry, ("tail",), (400, 250, 150, 90, 50, 25), "ms release"),
    "level": (ops.level_offset, ("gain",), (1.5, 3, 6, 9, 12, 18), "dB"),
    "timing": (ops.timing, ("jitter",), (5, 10, 20, 35, 55, 80), "ms std"),
    "width": (ops.width, ("side",), (0.8, 0.6, 0.4, 0.2, 0.1, 0.0), "side gain, 0 = lost"),
    "pan": (ops.pan, ("balance",), (1, 2, 3, 5, 8, 12), "dB balance"),
}
STEREO_AXES = {"width", "pan"}
AXIS_NAMES = tuple(AXES)
NEEDS_NOTES = {"wrong_notes", "timing"}
LEVELS = 6


@dataclass(frozen=True)
class Spec:
    source: str
    axis: str  # "clean" for the undamaged reference
    variant: str
    level_idx: int  # 0 based; ignored for clean
    seed: int

    @property
    def id(self):
        if self.axis == "clean":
            return f"{self.source}-clean-s{self.seed}"
        return f"{self.source}-{self.axis}-{self.variant}-L{self.level_idx}-s{self.seed}"

    @property
    def severity(self):
        return 0.0 if self.axis == "clean" else (self.level_idx + 1) / LEVELS

    @property
    def level(self):
        return None if self.axis == "clean" else AXES[self.axis][2][self.level_idx]

    def rng(self):
        return np.random.default_rng(int.from_bytes(hashlib.sha1(self.id.encode()).digest()[:8], "big"))


def grid(sources, seeds, mono=()):
    """Every spec for the sources and the seed range, plus one clean clip per source. The width axis
    is skipped for `mono` sources (nothing to narrow, the clip would equal the clean one)."""
    out = [Spec(s, "clean", "", 0, 0) for s in sources]
    for s in sources:
        for axis, (_, variants, levels, _) in AXES.items():
            if axis == "width" and s in mono:
                continue
            for v in variants:
                for li in range(len(levels)):
                    out += [Spec(s, axis, v, li, seed) for seed in seeds]
    return out


def _per_channel(fn, x, rng_factory, *args):
    """Apply a one-channel operator to each channel with identically seeded generators, so both
    channels get the same random choices (same notes hit, same cut frequency, same jitter)."""
    return np.stack([fn(x[:, c], rng_factory(), *args) for c in range(x.shape[1])], axis=1)


def render(spec, x, notes):
    """The damaged clip for `spec` from stereo source audio x (n, 2), then equal RMS to x unless it
    is a level clip, then clipped to [-1, 1]."""
    if spec.axis == "clean":
        return x.copy()
    fn = AXES[spec.axis][0]
    if spec.axis in STEREO_AXES:
        y = fn(x, spec.rng(), spec.level)
    elif spec.axis == "wrong_notes":
        y = _per_channel(fn, x, spec.rng, spec.level, notes, spec.variant)
    elif spec.axis == "timing":
        y = _per_channel(fn, x, spec.rng, spec.level, notes)
    elif spec.axis in ("harsh", "thin"):
        y = _per_channel(fn, x, spec.rng, spec.level, spec.variant)
    else:
        y = _per_channel(fn, x, spec.rng, spec.level)
    if spec.axis != "level":
        y = y * (np.sqrt(np.mean(x ** 2)) / (np.sqrt(np.mean(y ** 2)) + 1e-12))
    return np.clip(y, -1.0, 1.0)
