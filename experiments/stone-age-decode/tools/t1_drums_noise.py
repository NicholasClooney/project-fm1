"""A small noise synth for the drum sounds of t1 that an FM1 (DX7) voice cannot reach, and its fit.

    python -I tools/t1_drums_noise.py <target.wav> <classes.json> <out folder> <class name>...

The metal tick, the second hat and the shaker are noise with a rise of 10 to
25 ms, a plateau and a decay that differs from band to band. A DX7 voice
gives clusters of lines with one envelope per operator, and its search stayed
6 dB from these hits. This synth is noise through a bank of bands about a
quarter octave wide, each with its own loudness curve: a list of levels at
fixed times after the strike, measured on the class's catalogued hits (what
the hit adds over the 20 ms before it), then a straight decay. No sample of
the recording is kept, and nothing is produced above the class's band.
Writes <out>/<name>.noise.json. See docs/research/t1-synth-drums.md.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_drums_lib as lib

KNOTS = (0.0, 0.004, 0.008, 0.014, 0.022, 0.032, 0.045, 0.062, 0.085, 0.115, 0.150)  # seconds after the start
PRE = 224  # samples before the grid position where the curve starts
NFFT, HOP = 256, 32
FLOOR_DB = -90.0
SECONDS = 0.6
MIN_DECAY, MAX_DECAY = 80.0, 1500.0  # dB per second after the last measured level


def edges(lo, hi):
    """Band edges in Hz from lo to hi: a quarter octave wide, at least 350 Hz."""
    out = [float(lo)]
    while out[-1] < hi:
        out.append(min(float(hi), out[-1] + max(350.0, out[-1] * 0.19)))
    if len(out) > 2 and out[-1] - out[-2] < 200:
        out.pop(-2)
    return out


def band_power(x, bounds):
    """Power per band and frame (hop 32 samples) of a mono signal."""
    frames = 1 + (len(x) - NFFT) // HOP
    win = np.hanning(NFFT)
    spec = np.abs(np.fft.rfft(np.stack([x[i * HOP:i * HOP + NFFT] * win for i in range(frames)]), axis=1)) ** 2
    freq = np.fft.rfftfreq(NFFT, 1 / lib.SR)
    return np.stack([spec[:, (freq >= a) & (freq < b)].sum(1) for a, b in zip(bounds[:-1], bounds[1:])])


def measure(mono, cls):
    """Voice parameters of a class from its catalogued hits."""
    lo = max(cls["lo"], cls.get("noise_lo", 0), min(h.get("lo", cls["lo"]) for h in cls["hits"]))
    bounds = edges(lo, min(cls["hi"], 10800.0))
    length = min(h["len"] for h in cls["hits"])
    knots = [k for k in KNOTS if k < length - 0.01]
    total = np.zeros((len(bounds) - 1, len(knots)))
    for h in cls["hits"]:
        start = lib.hit_pos(h["bar"], h["step"]) - PRE
        back = band_power(mono[start - int(0.02 * lib.SR) - NFFT:start], bounds).mean(1)
        power = band_power(mono[start - NFFT // 2:start + int(length * lib.SR) + NFFT], bounds)
        added = np.maximum(power - 2 * back[:, None], 0)  # twice: noise in what was sounding must not pass as the hit
        at = [int(k * lib.SR / HOP) for k in knots] + [int(length * lib.SR / HOP)]
        total += np.stack([added[:, a:max(b, a + 1)].mean(1) for a, b in zip(at[:-1], at[1:])], 1)
    level = 10 * np.log10(total / len(cls["hits"]) + 1e-20)
    level -= level.max()
    level = np.maximum(level, FLOOR_DB)
    bands = []
    for k in range(len(bounds) - 1):
        span = knots[-1] - knots[-3]
        decay = float(np.clip((level[k, -3] - level[k, -1]) / span, MIN_DECAY, MAX_DECAY))
        bands.append(dict(lo=round(bounds[k]), hi=round(bounds[k + 1]), levels_db=[round(float(v), 1) for v in level[k]],
                          decay_db_s=round(decay)))
    return dict(type="noise", name=cls["name"], knots=list(knots), bands=bands, shift=-PRE // 16, seed=len(cls["name"]) + 7)


def note(params, level_db=0.0):
    """Mono samples of one hit, level_db above or below the measured hit."""
    n = int(SECONDS * lib.SR)
    spectrum = np.fft.rfft(np.random.default_rng(params["seed"]).standard_normal(n))
    freq = np.fft.rfftfreq(n, 1 / lib.SR)
    t = np.arange(n) / lib.SR
    knots = params["knots"]
    out = np.zeros(n)
    for b in params["bands"]:
        x = np.fft.irfft(spectrum * ((freq >= b["lo"]) & (freq < b["hi"])), n)
        x /= np.sqrt((x ** 2).mean()) + 1e-20
        db = np.interp(t, knots, b["levels_db"])
        late = t > knots[-1]
        db[late] = b["levels_db"][-1] - b["decay_db_s"] * (t[late] - knots[-1])
        out += x * 10 ** (np.maximum(db, -140.0) / 20) * (db > FLOOR_DB + 1)
    out[:32] *= np.linspace(0, 1, 32)
    return out * 10 ** (level_db / 20) * 0.1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("classes")
    ap.add_argument("out")
    ap.add_argument("names", nargs="+")
    a = ap.parse_args()
    y, sr = sf.read(a.wav)
    assert sr == lib.SR
    mono = y.mean(1)
    classes = {c["name"]: c for c in json.loads(Path(a.classes).read_text())["classes"]}
    for number, name in enumerate(a.names):
        p = measure(mono, classes[name])
        p["note"] = 96 + number  # the key its MIDI track uses
        (Path(a.out) / f"{name}.noise.json").write_text(json.dumps(p, indent=1) + "\n")
        print(name, len(p["bands"]), "bands from", p["bands"][0]["lo"], "to", p["bands"][-1]["hi"], "Hz,", len(p["knots"]), "levels each")


if __name__ == "__main__":
    main()
