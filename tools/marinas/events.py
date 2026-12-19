"""Score events: what is played. Pitch is a (fractional) MIDI number."""
from __future__ import annotations
import json, math
from dataclasses import dataclass, field, asdict


def midi_to_hz(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


def hz_to_midi(f: float) -> float:
    return 69.0 + 12.0 * math.log2(f / 440.0)


@dataclass(frozen=True)
class Note:
    """One event.

    instrument: registry instrument name ("drum", "woodblock", "bass", "flute"...).
    pitch:      MIDI number, fractional allowed (the drum/wood 'pitch' is the
                fundamental of the hit, not a tuned note).
    t0, dur:    seconds. dur meaning is instrument specific but always >= 0
                (sounding length for pitched voices, ring-out hint for hits).
    vel:        linear amplitude-like velocity, ~0..1 (Performance maps it).
    confirmed:  False when the transcription of this note is not trusted.
                Fitting masks/down-weights these; rendering still plays them.
    bright:     optional per-note colour, 0 = instrument default (woodblock noise tail).
    """
    instrument: str
    pitch: float
    t0: float
    dur: float
    vel: float
    confirmed: bool = True
    bright: float = 0.0

    @property
    def hz(self) -> float:
        return midi_to_hz(self.pitch)

    @property
    def t1(self) -> float:
        return self.t0 + self.dur


@dataclass(frozen=True)
class Score:
    """Ordered notes plus total length in seconds."""
    notes: tuple[Note, ...]
    length: float

    def __post_init__(self):
        object.__setattr__(self, "notes", tuple(sorted(self.notes, key=lambda n: (n.t0, n.instrument, n.pitch))))

    def for_instrument(self, *names: str) -> "Score":
        return Score(tuple(n for n in self.notes if n.instrument in names), self.length)

    def window(self, t0: float, t1: float) -> "Score":
        """Notes starting before t1 (so tails of earlier notes still ring into [t0,t1]).
        Length becomes t1. Output times are NOT shifted: slice the audio instead."""
        return Score(tuple(n for n in self.notes if n.t0 < t1), min(self.length, t1))

    def with_confirmed(self, flag: bool, pred=None) -> "Score":
        return Score(tuple(Note(**{**asdict(n), "confirmed": flag}) if (pred is None or pred(n)) else n
                           for n in self.notes), self.length)

    def unconfirmed_spans(self, pad: float = 0.05):
        return [(n.t0 - pad, n.t0 + max(n.dur, 0.1) + pad) for n in self.notes if not n.confirmed]

    def shifted(self, dt: float, length: float | None = None) -> "Score":
        return Score(tuple(Note(**{**asdict(n), "t0": n.t0 + dt}) for n in self.notes),
                     self.length + dt if length is None else length)

    def to_json(self) -> str:
        return json.dumps({"length": self.length, "notes": [asdict(n) for n in self.notes]})

    @staticmethod
    def from_json(s: str) -> "Score":
        d = json.loads(s)
        return Score(tuple(Note(**n) for n in d["notes"]), d["length"])
