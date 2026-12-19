"""Built-in instruments for the Marinas kit, ported from F's engine.py as physical models.

Defaults reproduce F's constants. Everything pitched is driven by Note.pitch only; the params
below never carry a tuning. The flute is searched like the others; flute-F (F's fixed values) stays as the baseline preset."""
import numpy as np
from scipy import signal
from .events import Note
from .params import ParamSpec as P
from .registry import REGISTRY, Component, Instrument

SR = 44100


def _env(t, attack, hold, tail):
    return np.minimum(1, t / attack) * np.exp(-np.maximum(t - hold, 0) / tail)


def _noise(rng, n, lo, hi, sr):
    hi = min(hi, 0.45 * sr)
    sos = signal.butter(2, [lo, hi], btype="bandpass", fs=sr, output="sos")
    a = signal.sosfilt(sos, rng.normal(size=n))
    return a / (a.std() + 1e-12)


def _t(n, sr):
    return np.arange(n) / sr


# ------------------------------------------------------------------ bass
def _bass_phase(note, p, t):
    return 2 * np.pi * note.hz * (t + p["bass.drop_time"] * (1 - np.exp(-t * p["bass.drop_rate"])))


def _bass_env(note, p, t):
    return _env(t, p["bass.attack"], note.dur + p["bass.hold_extra"], p["bass.release"])


def synth_bass_low(note, p, perf, rng, sr):
    t = _t(24000, sr); ph = _bass_phase(note, p, t)
    return .92 * perf.amp(note.vel) * .88 * np.sin(ph) * _bass_env(note, p, t)


def synth_bass_upper(note, p, perf, rng, sr):
    t = _t(24000, sr); ph = _bass_phase(note, p, t)
    a = (p["bass.h2_amp"] * np.sin(2 * ph + p["bass.pm_index"] * np.exp(-t * p["bass.pm_decay"]) * np.sin(ph))
         + .155 * np.sin(3 * ph + .3) * np.exp(-t * p["bass.h3_decay"])
         + .075 * np.sin(4 * ph) * np.exp(-t * p["bass.h4_decay"]))
    return .92 * perf.amp(note.vel) * a * _bass_env(note, p, t)


# ------------------------------------------------------------------ drum
def _drum_phase(note, p, t):
    return 2 * np.pi * note.hz * (t + p["drum.drop_time"] * (1 - np.exp(-t * p["drum.drop_rate"])))


def synth_skin(note, p, perf, rng, sr):
    t = _t(21000, sr); ph = _drum_phase(note, p, t)
    a = (np.sin(ph) + .22 * np.sin(p["drum.m1_ratio"] * ph + .8) * np.exp(-p["drum.m1_decay"] * t)
         + .24 * np.sin(p["drum.m2_ratio"] * ph) * np.exp(-p["drum.m2_decay"] * t)
         + .13 * np.sin(p["drum.m3_ratio"] * ph) * np.exp(-p["drum.m3_decay"] * t))
    return .98 * perf.amp(note.vel) * a * _env(t, .005, .031, note.dur * p["drum.skin_tail"])


def synth_palm(note, p, perf, rng, sr):
    t = _t(21000, sr); v = perf.amp(note.vel)
    hi = .98 * v * .29 * _noise(rng, t.size, p["palm.hi_lo"], p["palm.hi_hi"], sr) * _env(t, .001, .003, .01 * p["palm.tail"])
    lo = v * .095 * p["palm.low_mix"] * _noise(rng, t.size, p["palm.lo_lo"], p["palm.lo_hi"], sr) * _env(t, .005, .014, .035 * p["palm.tail"])
    return hi + lo


def synth_ring(note, p, perf, rng, sr):
    t = _t(21000, sr); ph = _drum_phase(note, p, t)
    ring = (.27 * np.sin(p["ring.r1"] * ph + .7) + .18 * np.sin(p["ring.r2"] * ph) + .09 * np.sin(p["ring.r3"] * ph))
    return perf.amp(note.vel) * ring * _env(t, .009, .025, p["ring.tail"])


# ------------------------------------------------------------------ woodblock (knock)
def _wood_phase(note, p, rng, sr):
    t = _t(13000, sr)
    return t, 2 * np.pi * note.hz * rng.uniform(1 - p["wood.detune"], 1 + p["wood.detune"]) * t


def _bright(note, perf):
    """Per-note noise colour. 0 means 'derive from velocity' so new notes at any velocity work."""
    return note.bright or float(np.clip(.02 + .4 * perf.amp(note.vel), .01, .09))


def synth_wood(note, p, perf, rng, sr):
    t, ph = _wood_phase(note, p, rng, sr)
    modes = [(1, 1, .036), (p["wood.r1"], .61, .024), (p["wood.r2"], .66, .026), (p["wood.r3"], .3, .016), (p["wood.r4"], .16, .012)]
    a = sum(g * np.sin(k * ph + rng.uniform(-.5, .5)) * _env(t, .003, .009, d * p["wood.decay"]) for k, g, d in modes)
    return 1.25 * perf.amp(note.vel) * a


def synth_tap(note, p, perf, rng, sr):
    t = _t(13000, sr); s = p["tap.tail"]
    h = (_noise(rng, t.size, p["tap.hi_lo"], p["tap.hi_hi"], sr) * _env(t, .002, .006, .013 * s)
         + .46 * _noise(rng, t.size, p["tap.lo_lo"], p["tap.lo_hi"], sr) * _env(t, .001, .003, .009 * s))
    return .77 * _bright(note, perf) * h


def synth_shell(note, p, perf, rng, sr):
    t, ph = _wood_phase(note, p, rng, sr)
    body = .38 * np.sin(p["shell.r1"] * ph) + .26 * np.sin(p["shell.r2"] * ph + .1) + .15 * np.sin(p["shell.r3"] * ph)
    return perf.amp(note.vel) * body * _env(t, .006, .012, p["shell.tail"])


def synth_rustle(note, p, perf, rng, sr):
    t = _t(13000, sr)
    return _bright(note, perf) * .22 * _noise(rng, t.size, p["rustle.lo"], p["rustle.hi"], sr) * _env(t, .012, .015, p["rustle.tail"])


# ------------------------------------------------------------------ tone ("resonance")
def synth_tone(note, p, perf, rng, sr):
    t = _t(14500, sr)
    return 1.22 * perf.amp(note.vel) * np.sin(2 * np.pi * note.hz * t) * _env(t, .009, p["tone.hold"], p["tone.tail"])


# ------------------------------------------------------------------ flute (lead), kept as F
def synth_flute(note, p, perf, rng, sr):
    n = int((note.dur + .15) * sr)
    t = _t(n, sr)
    vib = 1 + perf.vib_depth * np.sin(2 * np.pi * perf.vib_rate * t) * np.clip((t - perf.vib_delay) * perf.vib_ramp, 0, 1)
    if perf.glide_semitones:
        vib = vib * 2.0 ** (-perf.glide_semitones / 12 * np.exp(-t / max(perf.glide_time, 1e-4)))
    ph = 2 * np.pi * note.hz * np.cumsum(vib) / sr
    s = np.sin
    a = (p["flute.h1"] * s(ph) + p["flute.h2"] * s(2 * ph + p["flute.pm"] * s(ph)) + p["flute.h3"] * s(3 * ph)) \
        * np.minimum(t / .022, 1) * (.55 + .45 * np.exp(-t * 2))
    return .9 * perf.amp(note.vel) * a * np.exp(-np.maximum(0, t - note.dur) * 34)


# ------------------------------------------------------------------ registration
def _spec(name, default, lo, hi, group, doc="", free=True):
    return P(name, default, lo, hi, group, doc, free)


SPECS = [
    # bass
    _spec("bass.drop_time", .0004, 0, .003, "pitch_drop", "bass pitch fall after onset, s equivalent"),
    _spec("bass.drop_rate", 55, 10, 200, "pitch_drop", "1/s"),
    _spec("bass.attack", .013, .003, .03, "tails"),
    _spec("bass.release", .109, .04, .3, "tails", "decay time constant s"),
    _spec("bass.hold_extra", .019, 0, .06, "tails"),
    _spec("bass.h2_amp", 1.0, 0, 2.0, "bass_harm"),
    _spec("bass.pm_index", .16, 0, 1.0, "bass_harm"),
    _spec("bass.pm_decay", 22, 5, 80, "bass_harm"),
    _spec("bass.h3_decay", 5, 1, 30, "bass_harm"),
    _spec("bass.h4_decay", 6, 1, 30, "bass_harm"),
    # drum
    _spec("drum.drop_time", .0018, 0, .006, "pitch_drop", "drum skin pitch fall after hit"),
    _spec("drum.drop_rate", 64, 20, 200, "pitch_drop"),
    _spec("drum.m1_ratio", 1.59, 1.3, 1.9, "drum_modes", "skin mode frequency ratio"),
    _spec("drum.m2_ratio", 2.19, 1.9, 2.6, "drum_modes"),
    _spec("drum.m3_ratio", 3.45, 3.0, 4.0, "drum_modes"),
    _spec("drum.m1_decay", 32, 8, 90, "drum_modes", "1/s amplitude decay"),
    _spec("drum.m2_decay", 15, 4, 60, "drum_modes"),
    _spec("drum.m3_decay", 41, 8, 120, "drum_modes"),
    _spec("drum.skin_tail", 1.47, .7, 2.6, "tails", "skin decay multiplier on note.dur"),
    _spec("ring.r1", 1.91, 1.6, 2.2, "drum_modes", "sympathetic ring ratios"),
    _spec("ring.r2", 2.37, 2.1, 2.7, "drum_modes"),
    _spec("ring.r3", 3.12, 2.8, 3.5, "drum_modes"),
    _spec("ring.tail", .085, .03, .3, "tails"),
    _spec("palm.hi_lo", 230, 100, 500, "noise_bw", "palm noise band edges Hz"),
    _spec("palm.hi_hi", 2200, 900, 5000, "noise_bw"),
    _spec("palm.lo_lo", 125, 60, 250, "noise_bw"),
    _spec("palm.lo_hi", 650, 300, 1400, "noise_bw"),
    _spec("palm.low_mix", 1.0, 0, 3, "noise_bw", "low band level relative to F"),
    _spec("palm.tail", 1.0, .4, 3, "tails"),
    # wood
    _spec("wood.r1", 1.11, 1.0, 1.35, "wood_res", "knock mode ratios"),
    _spec("wood.r2", 1.47, 1.3, 1.8, "wood_res"),
    _spec("wood.r3", 2.76, 2.3, 3.2, "wood_res"),
    _spec("wood.r4", 3.73, 3.2, 4.3, "wood_res"),
    _spec("wood.decay", 1.15, .5, 2.6, "tails", "mode decay multiplier"),
    _spec("wood.detune", .004, 0, .02, "wood_res", "random per-hit detune fraction (not tuning)"),
    _spec("shell.r1", .52, .35, .7, "wood_res", "body resonance ratios"),
    _spec("shell.r2", .793, .6, 1.0, "wood_res"),
    _spec("shell.r3", 1.013, .9, 1.2, "wood_res"),
    _spec("shell.tail", .058, .02, .2, "tails"),
    _spec("tap.hi_lo", 950, 400, 2000, "noise_bw"),
    _spec("tap.hi_hi", 6300, 3000, 12000, "noise_bw"),
    _spec("tap.lo_lo", 410, 200, 800, "noise_bw"),
    _spec("tap.lo_hi", 1400, 700, 3000, "noise_bw"),
    _spec("tap.tail", 1.0, .4, 3, "tails"),
    _spec("rustle.lo", 810, 400, 1800, "noise_bw"),
    _spec("rustle.hi", 8200, 3000, 14000, "noise_bw"),
    _spec("rustle.tail", .042, .015, .15, "tails"),
    # tone
    _spec("tone.hold", .046, .01, .15, "tails"),
    _spec("tone.tail", .078, .02, .25, "tails"),
    # room
    _spec("room.reflect", 1.0, 0, 3, "room", "early reflection gain multiplier"),
    _spec("room.ir_tau", .083, .02, .3, "room"),
    _spec("room.ir_gain", .107, 0, .35, "room"),
    _spec("room.ir_lo", 150, 60, 400, "room"),
    _spec("room.ir_hi", 7300, 3000, 12000, "room"),
    # flute: defaults are F's values (preset flute-F); free since M23 unfroze it
    _spec("flute.h1", .29, 0, 1, "flute_harm"),
    _spec("flute.h2", .43, 0, 1, "flute_harm"),
    _spec("flute.h3", .07, 0, 1, "flute_harm"),
    _spec("flute.pm", .32, 0, 1, "flute_harm"),
]
FLUTE_F = {"flute.h1": .29, "flute.h2": .43, "flute.h3": .07, "flute.pm": .32}   # baseline, never edit
REGISTRY.add_params(SPECS)

_BASS = ("bass.drop_time", "bass.drop_rate", "bass.attack", "bass.release", "bass.hold_extra")
_BASSU = _BASS + ("bass.h2_amp", "bass.pm_index", "bass.pm_decay", "bass.h3_decay", "bass.h4_decay")
_DRUM = ("drum.drop_time", "drum.drop_rate")
_WOOD = ("wood.r1", "wood.r2", "wood.r3", "wood.r4", "wood.decay", "wood.detune")
_SHELL = ("wood.detune", "shell.r1", "shell.r2", "shell.r3", "shell.tail")
_hi = lambda n: n.pitch > 69 + 12 * np.log2(470 / 440)


def _install():
    C = Component
    REGISTRY.add_instrument(Instrument("bass", (
        C("bass_low", "bass", synth_bass_low, _BASS, .08),
        C("bass_upper", "bass", synth_bass_upper, _BASSU, .08))))
    REGISTRY.add_instrument(Instrument("drum", (
        C("skin", "drum", synth_skin, _DRUM + ("drum.m1_ratio", "drum.m2_ratio", "drum.m3_ratio", "drum.m1_decay", "drum.m2_decay", "drum.m3_decay", "drum.skin_tail")),
        C("palm", "drum", synth_palm, ("palm.hi_lo", "palm.hi_hi", "palm.lo_lo", "palm.lo_hi", "palm.low_mix", "palm.tail")),
        C("ring", "drum", synth_ring, _DRUM + ("ring.r1", "ring.r2", "ring.r3", "ring.tail"), offset=.002))))
    REGISTRY.add_instrument(Instrument("woodblock", (
        C("wood_high", "woodblock", synth_wood, _WOOD, select=_hi),
        C("wood_low", "woodblock", synth_wood, _WOOD, select=lambda n: not _hi(n)),
        C("tap", "woodblock", synth_tap, ("tap.hi_lo", "tap.hi_hi", "tap.lo_lo", "tap.lo_hi", "tap.tail")),
        C("shell", "woodblock", synth_shell, _SHELL, offset=.003),
        C("rustle", "woodblock", synth_rustle, ("rustle.lo", "rustle.hi", "rustle.tail")))))
    REGISTRY.add_instrument(Instrument("tone", (
        C("resonance", "tone", synth_tone, ("tone.hold", "tone.tail")),)))
    REGISTRY.add_instrument(Instrument("flute", (
        C("flute", "flute", synth_flute, ("flute.h1", "flute.h2", "flute.h3", "flute.pm"), tail_tau=0, post="echo"),),
        presets={"flute-F": dict(FLUTE_F)}, fixed_gain=.45))


_install()
