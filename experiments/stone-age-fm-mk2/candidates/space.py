"""Level and space for the high FM layer: high-band level fit, reverb, delay (numpy, mono).

Level: the layer is scaled so that its energy above HI_HZ, inside the note spans, equals that of
the Demucs 'other' stem of the original window (closed form, no search). Whole-mix RMS matching
(rounds 1 to 3) hid how much quieter the layer was in the band where the original's high notes live.
Space: a synthetic reverb (pre-delay, RT60, wet, high-shelf on the tail) and a feedback delay.
FM1 hardware has reverb (type room/hall/plate, decay, mix), delay (decay, rate, mix) and a filter;
pre-delay and a tail shelf do not exist on the device. See docs/technical/level-and-space.md.
"""
import numpy as np
from scipy.signal import fftconvolve

from . import build as b

HI_HZ = 1000.0
SHELF_HZ = 4000.0
PARAM_RANGES = {  # name: (low, high); FM1_FREE params exist on the device, the rest do not
    "rt60": (0.3, 4.0), "wet": (0.0, 1.2), "predelay": (0.0, 0.12), "shelf_db": (-12.0, 9.0),
    "delay_s": (0.08, 0.5), "delay_fb": (0.0, 0.6), "delay_wet": (0.0, 0.6),
}
FM1_FREE = ("rt60", "wet", "delay_s", "delay_fb", "delay_wet")
DRY = {"rt60": 1.0, "wet": 0.0, "predelay": 0.0, "shelf_db": 0.0, "delay_s": 0.25, "delay_fb": 0.0, "delay_wet": 0.0}


def hi_energy(x, sr=b.SR, mask=None, fc=HI_HZ):
    """Energy above fc (zero-phase FFT high-pass), optionally only where mask (bool per sample) is set."""
    spec = np.fft.rfft(x)
    spec[np.fft.rfftfreq(len(x), 1 / sr) < fc] = 0
    y = np.fft.irfft(spec, len(x))
    return float(np.sum((y if mask is None else y[mask]) ** 2))


def note_mask(notes, n, sr=b.SR, tail=0.3):
    """Bool mask of the samples inside note spans (+ tail s). notes: (tick, key, dur_ticks, vel)."""
    m = np.zeros(n, bool)
    for t, _, d, _ in notes:
        a = int(t / b.TICKS_PER_SEC * sr)
        e = int((t + d) / b.TICKS_PER_SEC * sr + tail * sr)
        m[max(a, 0):max(e, 0)] = True
    return m


def level_gain(layer, target, mask, sr=b.SR):
    """Gain g so that hi_energy(g * layer) == hi_energy(target) inside the mask."""
    el = hi_energy(layer, sr, mask)
    return float(np.sqrt(hi_energy(target, sr, mask) / el)) if el > 0 else 0.0


def reverb_ir(sr, rt60, predelay, shelf_db, seed=0):
    n = int((predelay + rt60 * 1.2) * sr) + 1
    t = np.arange(n) / sr - predelay
    noise = np.random.default_rng(seed).standard_normal(n)
    ir = np.where(t >= 0, noise * np.exp(-6.9 * np.maximum(t, 0) / rt60), 0.0)
    spec = np.fft.rfft(ir)
    f = np.fft.rfftfreq(n, 1 / sr)
    gain = 10 ** (shelf_db / 20 * (1 / (1 + np.exp(-(f - SHELF_HZ) / 800))))  # smooth shelf above SHELF_HZ
    ir = np.fft.irfft(spec * gain, n)
    return ir / (np.sqrt(np.sum(ir ** 2)) + 1e-12)


def apply_space(x, p, sr=b.SR):
    """Dry layer -> layer with reverb (wet = wet-signal RMS relative to the dry RMS) and feedback delay."""
    out = x.copy()
    rms = np.sqrt(np.mean(x ** 2)) + 1e-12
    if p["wet"] > 1e-3:
        w = fftconvolve(x, reverb_ir(sr, p["rt60"], p["predelay"], p["shelf_db"]))[:len(x)]
        out = out + w * (p["wet"] * rms / (np.sqrt(np.mean(w ** 2)) + 1e-12))
    if p["delay_wet"] > 1e-3 and p["delay_fb"] > 1e-3:
        d, g, tap = int(p["delay_s"] * sr), p["delay_fb"], np.zeros(len(x))
        k, amp = 1, g
        while k * d < len(x) and amp > 0.02:
            tap[k * d:] += amp * x[:len(x) - k * d]
            k, amp = k + 1, amp * g
        out = out + p["delay_wet"] * tap
    return out


def clip_params(p, free_only=False):
    q = dict(DRY)
    for k, (lo, hi) in PARAM_RANGES.items():
        if free_only and k not in FM1_FREE:
            continue
        q[k] = round(float(min(hi, max(lo, p.get(k, DRY[k])))), 3)
    return q


def key_of(p):
    return ",".join(f"{k}={p[k]}" for k in sorted(PARAM_RANGES))
