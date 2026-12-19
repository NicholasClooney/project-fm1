"""Stateless renderer: render(score, params, perf, seed) -> float64 mono at SR.

Same inputs give the same samples. Internally each Component's audio (after room/echo, split into
attack/tail layers) is cached by (component, seed, the params it uses, its notes, performance), so
changing one physical parameter only re-renders the components that use it. No source audio is used."""
from __future__ import annotations
import zlib
from collections import OrderedDict
import numpy as np
from scipy import signal
from .events import Score
from .params import TimbreParams
from .perf import Performance
from .registry import REGISTRY

SR = 44100
DELAYS = ((.017, .065), (.033, .055), (.059, .034))
ECHO = (.073, .116, .306)


def _crc(s: str) -> int:
    return zlib.crc32(s.encode())


class Renderer:
    def __init__(self, sr: int = SR, cache_size: int = 1024):
        self.sr = sr
        self.cache: OrderedDict = OrderedDict()
        self.cache_size = cache_size
        self.hits = self.misses = 0

    # -- cache helpers
    def _get(self, key, make):
        if key in self.cache:
            self.hits += 1
            self.cache.move_to_end(key)
            return self.cache[key]
        self.misses += 1
        v = make()
        self.cache[key] = v
        if len(self.cache) > self.cache_size:
            self.cache.popitem(last=False)
        return v

    def room_ir(self, vals, seed):
        reflect, tau, gain, lo, hi = vals
        def make():
            t = np.arange(round(.51 * self.sr)) / self.sr
            rng = np.random.default_rng([seed, _crc("room")])
            ir = rng.normal(size=len(t)) * np.exp(-t / tau) * np.clip((t - .008) / .014, 0, 1)
            ir = signal.sosfilt(signal.butter(2, [lo, min(hi, .45 * self.sr)], fs=self.sr, btype="bandpass", output="sos"), ir)
            return ir * (gain / (np.linalg.norm(ir) + 1e-12))
        return self._get(("ir", vals, seed), make)

    def component(self, comp, notes, params: TimbreParams, perf: Performance, seed: int, n: int):
        """Return (attack, tail) layers (tail None when the component has no split)."""
        names = comp.all_uses
        vals = params.resolved(names)
        key = ("c", comp.name, seed, vals, perf, n, notes)
        return self._get(key, lambda: self._make(comp, notes, names, vals, params, perf, seed, n))

    def _make(self, comp, notes, names, vals, params, perf, seed, n):
        p = dict(zip(names, vals))
        a = np.zeros(n); b = np.zeros(n) if comp.tail_tau else None
        for note in notes:
            rng = np.random.default_rng([seed, _crc(comp.name), _crc(f"{note.instrument}/{note.t0:.5f}/{note.pitch:.4f}")])
            y = comp.synth(note, p, perf, rng, self.sr)
            i = round(self.sr * (note.t0 + comp.offset))
            if i >= n or i < 0:
                continue
            y = y[: n - i]
            if comp.tail_tau:
                tail = 1 - np.exp(-np.arange(len(y)) / self.sr / comp.tail_tau)
                a[i:i + len(y)] += y * (1 - tail)
                b[i:i + len(y)] += y * tail
            else:
                a[i:i + len(y)] += y
        for layer in (a, b):
            if layer is None:
                continue
            if comp.post == "room":
                reflect = p["room.reflect"]
                for delay, g in DELAYS:
                    h = round(self.sr * delay)
                    layer[h:] += layer[:-h] * (g * reflect)
                ir = self.room_ir(tuple(p[k] for k in ("room.reflect", "room.ir_tau", "room.ir_gain", "room.ir_lo", "room.ir_hi")), seed)
                layer += signal.fftconvolve(layer, ir)[:n]
            elif comp.post == "echo":
                for delay in ECHO:
                    h = int(delay * self.sr)
                    layer[h:] += .095 * layer[:-h]
        return a, b

    def components(self, score: Score, params: TimbreParams | None = None, perf: Performance | None = None,
                   seed: int = 98, only=None) -> dict:
        """name -> (attack, tail|None) for every component (or those in `only`)."""
        params = params or TimbreParams(); perf = perf or Performance()
        n = round(score.length * self.sr)
        out = {}
        for inst in REGISTRY.instruments.values():
            for comp in inst.components:
                if only is not None and comp.name not in only and inst.name not in only:
                    continue
                notes = tuple(x for x in score.notes if x.instrument == inst.name and (comp.select is None or comp.select(x)))
                out[comp.name] = self.component(comp, notes, params, perf, seed, n)
        return out

    def mix(self, parts: dict, params: TimbreParams, n: int, full: bool = True) -> np.ndarray:
        y = np.zeros(n)
        for inst in REGISTRY.instruments.values():
            for comp in inst.components:
                if comp.name not in parts:
                    continue
                a, b = parts[comp.name]
                if comp.tail_tau:
                    y += a * params.gains.get(comp.name + "_attack", 1.0) + b * params.gains.get(comp.name + "_tail", 1.0)
                else:
                    y += a * inst.fixed_gain * params.gains.get(comp.name, 1.0)
        if full and n > 4410:
            y[-4410:] *= np.linspace(1, 0, 4410)
        return 21855 / 32768 * np.tanh(1.65 * y)

    def render(self, score, params=None, perf=None, seed: int = 98) -> np.ndarray:
        params = params or TimbreParams()
        parts = self.components(score, params, perf, seed)
        return self.mix(parts, params, round(score.length * self.sr))


_DEFAULT = Renderer()


def render(score: Score, params: TimbreParams | None = None, perf: Performance | None = None, seed: int = 98) -> np.ndarray:
    return _DEFAULT.render(score, params, perf, seed)


def render_components(score, params=None, perf=None, seed: int = 98, only=None):
    return _DEFAULT.components(score, params, perf, seed, only)
