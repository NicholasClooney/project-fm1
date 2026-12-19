"""Instrument registry. An Instrument groups synthesis Components (a drum = skin + ring + palm).
Components are what gets rendered, cached and gain-fitted. Other workers add instruments by
calling REGISTRY.add_instrument(...) with their own Components and ParamSpecs."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable
from .params import ParamSpec

ROOM_NAMES = ("room.reflect", "room.ir_tau", "room.ir_gain", "room.ir_lo", "room.ir_hi")


@dataclass(frozen=True)
class Component:
    """synth(note, p, perf, rng, sr) -> 1-D array from the note onset (the renderer places it).
    p maps param name -> float for `uses`. Gain split: attack/tail crossfade with time constant
    tail_tau (0 = single gain). post: "room" (shared rhythm room), "echo" (lead delays) or None."""
    name: str
    instrument: str
    synth: Callable
    uses: tuple
    tail_tau: float = 0.038
    post: str | None = "room"
    select: Callable | None = None      # which notes of the instrument feed this component
    offset: float = 0.0                 # onset offset added to note.t0 (s)

    @property
    def all_uses(self):
        return self.uses + (ROOM_NAMES if self.post == "room" else ())

    @property
    def gain_names(self):
        return (self.name + "_attack", self.name + "_tail") if self.tail_tau else (self.name,)


@dataclass(frozen=True)
class Instrument:
    name: str
    components: tuple
    presets: dict = field(default_factory=dict)   # preset name -> {param name: value}
    fixed_gain: float = 1.0                        # lead-like instruments with no fitted gains


class Registry:
    def __init__(self):
        self._specs: dict[str, ParamSpec] = {}
        self.instruments: dict[str, Instrument] = {}

    def add_params(self, specs):
        for s in specs:
            if s.name in self._specs and self._specs[s.name] != s:
                raise ValueError(f"param {s.name} already registered differently")
            self._specs[s.name] = s

    def add_instrument(self, inst: Instrument):
        self.instruments[inst.name] = inst

    def specs(self):
        return self._specs

    def components(self, instruments=None):
        return [c for i in self.instruments.values() if instruments is None or i.name in instruments
                for c in i.components]

    def component_for(self, note, instrument_components):
        return [c for c in instrument_components if c.select is None or c.select(note)]

    def groups(self):
        g = {}
        for s in self._specs.values():
            if s.free:
                g.setdefault(s.group, []).append(s.name)
        return g

    def preset(self, instrument: str, name: str):
        from .params import TimbreParams
        return TimbreParams(dict(self.instruments[instrument].presets[name]))


REGISTRY = Registry()
