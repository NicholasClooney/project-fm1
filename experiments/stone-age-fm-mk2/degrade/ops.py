"""Damage operators: audio in, audio out, one user-facing tag each.

Most operators take one channel (a mono float array) at SR, a numpy Generator and the physical `level` of the
damage, and return an array of the same length. They are pure and deterministic given the
generator. Wrong notes, dry and timing work on the whole mix (the stems are not separate here).
"""
import numpy as np
from scipy import signal

SR = 44100  # native rate of the t0 track
HOP = 128  # envelope hop for the tail shortener
FADE = 0.005  # crossfade seconds at every splice


# ---- notes ----------------------------------------------------------------------
def usable_notes(notes, min_dur=0.08, length_s=None):
    """Notes (dicts start_s, dur_s) long enough to carry a splice, sorted by start, inside the clip."""
    out = [n for n in notes if n["dur_s"] >= min_dur and (length_s is None or n["start_s"] + min_dur < length_s)]
    return sorted(out, key=lambda n: n["start_s"])


def onsets(notes, length_s=None, gap=0.03):
    """Distinct onset times (s), at least `gap` apart."""
    out = []
    for t in sorted(n["start_s"] for n in notes):
        if (length_s is None or t < length_s) and (not out or t - out[-1] >= gap):
            out.append(t)
    return out


# ---- splice helper ----------------------------------------------------------------
def _ramp(n, centre, width):
    """0 before `centre`, 1 after, linear over `width` samples."""
    return np.clip((np.arange(n) - centre) / max(width, 1) + 0.5, 0.0, 1.0)


def _splice(x, a, b, piece):
    """Replace x[a:b] by `piece` (len b-a) with FADE crossfades at both ends."""
    n, w = len(x), FADE * SR
    mask = _ramp(n, a, w) - _ramp(n, b, w)
    full = np.zeros(n)
    full[a:b] = piece
    return x * (1 - mask) + full * mask


# ---- wrong notes ---------------------------------------------------------------------
def wrong_notes(x, rng, level, notes, variant="shift"):
    """`level` notes played wrong. variant 'shift': the stretch under each note is resampled by
    1 to 3 semitones up or down (pitch and speed change together, like a sampler). variant 'swap':
    the stretches under random pairs of notes trade places."""
    n = len(x)
    pool = usable_notes(notes, length_s=n / SR)
    if len(pool) < 2:
        return x.copy()
    count = int(min(level, len(pool) if variant == "shift" else len(pool) // 2))
    out = x.copy()
    if variant == "shift":
        for i in rng.choice(len(pool), size=count, replace=False):
            a = int(pool[i]["start_s"] * SR)
            length = int(min(pool[i]["dur_s"], 0.3) * SR)
            b = min(a + length, n)
            semis = float(rng.choice([-3, -2, -1, 1, 2, 3]) + rng.uniform(-0.2, 0.2))
            ratio = 2 ** (semis / 12)
            pos = np.minimum(a + np.arange(b - a) * ratio, n - 1)
            out = _splice(out, a, b, np.interp(pos, np.arange(n), x))
    else:
        order = rng.permutation(len(pool))
        for k in range(count):
            i, j = order[2 * k], order[2 * k + 1]
            a, c = int(pool[i]["start_s"] * SR), int(pool[j]["start_s"] * SR)
            length = int(min(pool[i]["dur_s"], pool[j]["dur_s"], 0.3) * SR)
            length = min(length, n - a, n - c, abs(a - c))
            if length <= 0:
                continue
            seg_a, seg_c = x[a:a + length].copy(), x[c:c + length].copy()
            out = _splice(out, a, a + length, seg_c)
            out = _splice(out, c, c + length, seg_a)
    return out


# ---- spectral ------------------------------------------------------------------------
def peaking(x, f0, gain_db, q=0.8):
    """RBJ peaking biquad."""
    a_ = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / SR
    al = np.sin(w0) / (2 * q)
    b = [1 + al * a_, -2 * np.cos(w0), 1 - al * a_]
    a = [1 + al / a_, -2 * np.cos(w0), 1 - al / a_]
    return signal.lfilter(b, a, x)


def muddy(x, rng, level):
    """Low-mid boost of `level` dB around 200 to 350 Hz."""
    return peaking(x, float(rng.uniform(200, 350)), level, q=0.7)


def harsh(x, rng, level, variant="eq"):
    """variant 'eq': 2 to 5 kHz boost of `level` dB. variant 'excite': adds saturated high band,
    the audio-domain stand-in for more FM brightness, `level` dB over the original high band."""
    if variant == "eq":
        return peaking(x, float(rng.uniform(2500, 4000)), level, q=0.8)
    sos = signal.butter(2, 2000, "highpass", fs=SR, output="sos")
    hi = signal.sosfilt(sos, x)
    d = 4 * hi / (np.std(hi) + 1e-9)
    sat = np.tanh(d) / 4 * (np.std(hi) + 1e-9)
    gain = 10 ** (level / 20) - 1
    return x + gain * sat


def thin(x, rng, level, variant="lowcut"):
    """variant 'lowcut': 2nd order high-pass at `level` Hz. 'narrow': band-pass from `level` Hz to
    min(10 x level, 9 kHz)."""
    fc = float(level)
    if variant == "lowcut":
        return signal.sosfilt(signal.butter(2, fc, "highpass", fs=SR, output="sos"), x)
    hi = min(fc * 10, 9000.0)
    return signal.sosfilt(signal.butter(2, [fc, hi], "bandpass", fs=SR, output="sos"), x)


# ---- space -------------------------------------------------------------------------
def dry(x, rng, level):
    """Shorter tail: a fast-release follower over a slow one gates what rings on after a note.
    `level` is the fast release in ms (smaller = drier)."""
    n = len(x)
    frames = n // HOP + 1
    pad = np.zeros(frames * HOP)
    pad[:n] = np.abs(x)
    env = pad.reshape(frames, HOP).max(axis=1)
    hop_s = HOP / SR
    slow, fast = np.empty(frames), np.empty(frames)
    ks, kf = np.exp(-hop_s / 1.5), np.exp(-hop_s / (level / 1000))
    s = f = 0.0
    for i in range(frames):
        s = max(env[i], s * ks)
        f = max(env[i], f * kf)
        slow[i], fast[i] = s, f
    g = np.clip(fast / (slow + 1e-9), 0.03, 1.0)
    g = np.interp(np.arange(n), (np.arange(frames) + 0.5) * HOP, g)
    return x * g


# ---- level and timing ------------------------------------------------------------------
def level_offset(x, rng, level):
    """Whole clip `level` dB louder or quieter (random sign)."""
    return x * 10 ** (float(rng.choice([-1, 1])) * level / 20)


def timing(x, rng, level, notes):
    """Every segment between note onsets is read `N(0, level ms)` early or late (hard shift with a
    short crossfade at each onset, so pitch does not wobble)."""
    n = len(x)
    cuts = [int(t * SR) for t in onsets(notes, n / SR)]
    cuts = [c for c in cuts if 0 < c < n]
    if not cuts:
        return x.copy()
    edges = [0] + cuts + [n]
    shifts = np.round(rng.normal(0, level / 1000 * SR, size=len(edges) - 1)).astype(int)
    shifts = np.clip(shifts, -int(0.15 * SR), int(0.15 * SR))
    idx = np.arange(n)
    out = np.zeros(n)
    w = FADE * SR
    for k in range(len(edges) - 1):
        left = _ramp(n, edges[k], w) if k > 0 else np.ones(n)
        right = _ramp(n, edges[k + 1], w) if k < len(edges) - 2 else np.zeros(n)
        out += (left - right) * x[np.clip(idx - shifts[k], 0, n - 1)]
    return out


# ---- stereo ---------------------------------------------------------------------------
def width(x, rng, level):
    """x is (n, 2). The side channel (L-R)/2 is scaled by `level` (1 = untouched, 0 = lost side, mono)."""
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    side = side * level
    return np.stack([mid + side, mid - side], axis=1)


def pan(x, rng, level):
    """x is (n, 2). Balance moved by `level` dB toward a random side: one channel up half, the other down half."""
    sign = float(rng.choice([-1, 1]))
    g = 10 ** (sign * level / 40)
    return np.stack([x[:, 0] / g, x[:, 1] * g], axis=1)
