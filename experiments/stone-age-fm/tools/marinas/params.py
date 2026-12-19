"""Bounded, physical timbre parameters. Pitch/tuning never lives here."""
from __future__ import annotations
import json
from dataclasses import dataclass, field
import numpy as np


@dataclass(frozen=True)
class ParamSpec:
    name: str
    default: float
    lo: float
    hi: float
    group: str          # ablation group, e.g. "drum_modes", "tails", "noise_bw", "frozen"
    doc: str = ""
    free: bool = True   # False: never searched (e.g. the flute, kept fixed)

    def clip(self, v: float) -> float:
        return float(min(max(v, self.lo), self.hi))


GAIN_BOUNDS = (0.27, 2.35)   # F's range; G also tests wider bounds


@dataclass(frozen=True)
class TimbreParams:
    """values: physical params by name. gains: per-component attack/tail gains
    ("skin_attack", "skin_tail"...), the inner-fit linear mix. Missing -> default/1."""
    values: dict = field(default_factory=dict)
    gains: dict = field(default_factory=dict)

    def get(self, name: str, spec: ParamSpec | None = None) -> float:
        if name in self.values:
            return self.values[name]
        return spec.default if spec else float("nan")

    def with_values(self, **kw) -> "TimbreParams":
        from .registry import REGISTRY
        specs = REGISTRY.specs()
        new = dict(self.values)
        for k, v in kw.items():
            k = k.replace("__", ".")
            if k not in specs:
                raise KeyError(k)
            s = specs[k]
            if not (s.lo - 1e-12 <= v <= s.hi + 1e-12):
                raise ValueError(f"{k}={v} outside [{s.lo},{s.hi}]")
            new[k] = float(v)
        return TimbreParams(new, dict(self.gains))

    def with_gains(self, gains: dict) -> "TimbreParams":
        return TimbreParams(dict(self.values), {**self.gains, **gains})

    def resolved(self, names) -> tuple:
        """Values for the given names with registry defaults filled in."""
        from .registry import REGISTRY
        specs = REGISTRY.specs()
        return tuple(float(self.values.get(n, specs[n].default)) for n in names)

    def vector(self, names) -> np.ndarray:
        """Normalised [0,1] coordinates for the outer search."""
        from .registry import REGISTRY
        specs = REGISTRY.specs()
        return np.array([(v - specs[n].lo) / (specs[n].hi - specs[n].lo)
                         for n, v in zip(names, self.resolved(names))])

    def from_vector(self, names, x) -> "TimbreParams":
        from .registry import REGISTRY
        specs = REGISTRY.specs()
        new = dict(self.values)
        for n, xi in zip(names, x):
            s = specs[n]
            new[n] = float(s.lo + min(max(xi, 0.0), 1.0) * (s.hi - s.lo))
        return TimbreParams(new, dict(self.gains))

    def boundary_hits(self, names=None, tol=0.01) -> list[str]:
        """Names of physical params within tol (fraction of range) of a bound."""
        from .registry import REGISTRY
        specs = REGISTRY.specs()
        out = []
        for n in (names or [k for k, s in specs.items() if s.free]):
            s = specs[n]
            v = self.values.get(n, s.default)
            f = (v - s.lo) / (s.hi - s.lo)
            if f < tol or f > 1 - tol:
                out.append(n)
        return out

    def to_json(self) -> str:
        return json.dumps({"values": self.values, "gains": self.gains}, indent=1, sort_keys=True)

    @staticmethod
    def from_json(s: str) -> "TimbreParams":
        d = json.loads(s)
        return TimbreParams(d.get("values", {}), d.get("gains", {}))

    def key(self, names) -> tuple:
        return self.resolved(names)
