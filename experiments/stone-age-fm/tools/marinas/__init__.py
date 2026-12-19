"""Marinas lab: score events, timbre params, renderer, fitting.

Layers (kept apart on purpose):
  events.py      Note / Score         what is played (transcription)
  params.py      ParamSpec / TimbreParams   how the instrument sounds (timbre)
  perf.py        Performance          how it is played (velocity, vibrato, glide)
  registry.py    Component / Instrument / REGISTRY
  instruments.py the physical synth models registered into REGISTRY
  render.py      render(score, params, perf, seed)  stateless, cached per component
  fit.py         inner gain fit + bounded outer timbre search
"""
from .events import Note, Score, hz_to_midi, midi_to_hz
from .params import ParamSpec, TimbreParams
from .perf import Performance
from .registry import Component, Instrument, REGISTRY
from . import instruments as _instruments  # noqa: F401  (registers built-ins)
from .render import render, render_components, Renderer, SR

__all__ = ["Note", "Score", "hz_to_midi", "midi_to_hz", "ParamSpec", "TimbreParams",
           "Performance", "Component", "Instrument", "REGISTRY", "render",
           "render_components", "Renderer", "SR"]
