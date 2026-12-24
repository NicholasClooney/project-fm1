"""Shared code for rebuilding t1's drum layer as FM1 (DX7) voices.

Grid and swing of t1, DX7 voice bytes from a plain parameter dict, the
simulator wrapper, and the mel features the voice search and the note fit
compare with. See docs/research/t1-synth-drums.md.
"""
import importlib
import sys
from pathlib import Path

import numpy as np

SR = 44100
BAR = 105808  # samples per bar of t1 (100.03 BPM)
BARS = 28
EIGHTH = 13226  # samples per 8th note
SWING = 7938  # an off-16th sits 0.30 beat after its 8th
TICKS = 480  # MIDI ticks per beat
HERE = Path(__file__).resolve().parent
FM1_CORE = HERE.parent.parent.parent / "lib" / "fm1-core"


def step_pos(step):
    """Sample offset of 16th step 0..15 inside a bar, on t1's swing."""
    return (step // 2) * EIGHTH + (step % 2) * SWING


def hit_pos(bar, step):
    """Sample position of a 1-based bar and a 0-based step."""
    return (bar - 1) * BAR + step_pos(step)


def step_tick(step):
    """MIDI tick of a step inside a bar: off-16ths at +0.30 beat."""
    return (step // 2) * (TICKS // 2) + (step % 2) * int(round(0.30 * TICKS))


# ---------- DX7 voice

OP_KEYS = ("ol", "mode", "coarse", "fine", "det", "r1", "r2", "r3", "r4", "l1", "l2", "l3", "l4", "kvs")
OP_OFF = dict(ol=0, mode=0, coarse=1, fine=0, det=7, r1=99, r2=99, r3=99, r4=99, l1=99, l2=99, l3=99, l4=0, kvs=0)
# carriers per algorithm (1-based operator numbers), for the algorithms used here
CARRIERS = {32: (1, 2, 3, 4, 5, 6), 5: (1, 3, 5), 31: (1, 2, 3, 4, 5), 22: (1, 3, 4, 5), 2: (1, 3), 18: (1,), 7: (1, 3)}


def op_bytes(o):
    """21 bytes of one operator. Level scaling off, rate scaling off."""
    return bytes([o["r1"], o["r2"], o["r3"], o["r4"], o["l1"], o["l2"], o["l3"], o["l4"],
                  39, 0, 0, 0, 0, 0, 0, o["kvs"], o["ol"], o["mode"], o["coarse"], o["fine"], o["det"]])


def voice_bytes(p, name=None, kvs=None):
    """155 VCED bytes from a voice dict: alg, fb, peg (r1..r4, l1..l4), ops (op1..op6).

    kvs, when given, is written as key velocity sensitivity on the carriers
    only, so velocity changes loudness and not tone.
    """
    v = bytearray()
    carriers = CARRIERS[p["alg"]]
    for number in range(6, 0, -1):
        o = dict(OP_OFF, **p["ops"][number - 1])
        if kvs is not None:
            o["kvs"] = kvs if number in carriers else 0
        v += op_bytes(o)
    peg = p.get("peg", [99, 99, 99, 99, 50, 50, 50, 50])
    v += bytes([*peg, p["alg"] - 1, p["fb"], 1, 35, 0, 0, 0, 1, 0, 0, 24])
    v += (name or p.get("name", "T1 DRUM"))[:10].ljust(10).encode()
    assert len(v) == 155
    return bytes(v)


def syx(voice):
    """Single voice dump: F0 43 00 00 01 1B <155> <checksum> F7."""
    return bytes([0xF0, 0x43, 0x00, 0x00, 0x01, 0x1B]) + voice + bytes([(-sum(voice)) & 0x7F, 0xF7])


def load_emu(folder=None):
    sys.path.insert(0, str(folder or FM1_CORE))
    return importlib.import_module("emu")


def play(emu, voice, note, velocity, seconds, gate):
    """Mono float64 of one note, note on at sample 0, note off after gate seconds."""
    events = [(0.0, "on", note, velocity)]
    if gate < seconds:
        events.append((gate, "off", note, 0))
    return emu.render([dict(voice=voice, channel=0, events=events)], seconds)[:, 0].astype(np.float64)


# ---------- features

_MEL = {}


def mel_matrix(nfft, nmel=72, fmin=30.0, fmax=11000.0):
    """Triangular mel filterbank (rows) for an rfft of nfft, plus band centres in Hz."""
    key = (nfft, nmel, fmin, fmax)
    if key not in _MEL:
        mel = lambda f: 2595 * np.log10(1 + np.asarray(f, float) / 700)
        inv = lambda m: 700 * (10 ** (np.asarray(m, float) / 2595) - 1)
        edges = inv(np.linspace(mel(fmin), mel(fmax), nmel + 2))
        f = np.fft.rfftfreq(nfft, 1 / SR)
        m = np.zeros((nmel, len(f)))
        for i in range(nmel):
            lo, mid, hi = edges[i], edges[i + 1], edges[i + 2]
            m[i] = np.clip(np.minimum((f - lo) / (mid - lo), (hi - f) / (hi - mid)), 0, None)
            if m[i].sum() == 0:  # narrower than one bin: take the nearest bin
                m[i, np.argmin(np.abs(f - mid))] = 1.0
            m[i] /= m[i].sum()
        _MEL[key] = (m, edges[1:-1])
    return _MEL[key]


def melpow(x, nfft, hop, nmel=72):
    """Mel power (bands, frames) of a mono signal; frames lie fully inside x."""
    m, _ = mel_matrix(nfft, nmel)
    if len(x) < nfft:
        x = np.pad(x, (0, nfft - len(x)))
    n = 1 + (len(x) - nfft) // hop
    idx = np.arange(nfft)[None, :] + hop * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(x[idx] * np.hanning(nfft), axis=1)) ** 2
    return m @ spec.T


def band_rows(nfft, lo, hi, nmel=72):
    _, centres = mel_matrix(nfft, nmel)
    return (centres >= lo) & (centres <= hi)


RES = ((1024, 128), (4096, 256))  # (window, hop): fine in time, fine in pitch
FLOOR_DB = 50.0


def db(p):
    return 10 * np.log10(p + 1e-14)


def peak_distance(target, synth, background=None):
    """How far apart two fine-band magnitude arrays are, 0 (same) to about 2, blind to level.

    Unlike the dB distance this is dominated by the loudest partials, so a
    voice whose strongest pitch sits in the wrong place scores badly.
    """
    n = min(target.shape[1], synth.shape[1])
    t, s = np.sqrt(target[:, :n]), np.sqrt(synth[:, :n])
    scale = float((t * s).sum() / ((s * s).sum() + 1e-20))
    mix = synth[:, :n] * scale ** 2
    if background is not None:
        mix = mix + background[:, :n]
    return float(np.abs(t - np.sqrt(mix)).sum() / (t.sum() + 1e-20))


def outside_db(x, lo, hi):
    """By how many dB the energy of x outside lo..hi Hz raises its total energy."""
    spectrum = np.abs(np.fft.rfft(x)) ** 2
    freq = np.fft.rfftfreq(len(x), 1 / SR)
    inside = spectrum[(freq >= lo) & (freq <= hi)].sum()
    return float(10 * np.log10(spectrum.sum() / (inside + 1e-20) + 1e-20))


def spectral_distance(target, synth, background=None, rows=None):
    """Mean absolute dB difference between two mel power arrays.

    The synth is scaled by the one gain that best matches the target, so the
    distance is blind to level. Bins more than FLOOR_DB below the target's
    peak count as silence. Returns (distance in dB, gain in dB).
    """
    if rows is not None:
        target, synth = target[rows], synth[rows]
        background = None if background is None else background[rows]
    n = min(target.shape[1], synth.shape[1])
    target, synth = target[:, :n], synth[:, :n]
    tdb = db(target)
    floor = tdb.max() - FLOOR_DB
    loud = tdb > floor + 25
    sdb = db(synth)
    gain = float(np.median((tdb - sdb)[loud])) if loud.any() else 0.0
    best = (1e9, gain)
    for g in (gain - 3, gain - 1.5, gain, gain + 1.5, gain + 3):
        mix = synth * 10 ** (g / 10)
        if background is not None:
            mix = mix + background[:, :n]
        d = float(np.abs(np.maximum(tdb, floor) - np.maximum(db(mix), floor)).mean())
        if d < best[0]:
            best = (d, g)
    return best
