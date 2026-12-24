"""Measure how much of t0's vocal-like whoops is left in a render.

Usage, from experiments/stone-age-decode:

    scratch/venv/bin/python -I tools/t0_vocal_check.py <whoops.wav> <render.wav> [more.wav]

<whoops.wav> is the Demucs `vocals` stem of the original (44.1 kHz, sample
aligned with it): the whoops alone, bars 21 to 28. For each render the script
fits the gain of that stem inside the render, bar by bar, and prints it in dB:
0 dB means the whoops are there at full level, as in the original. A render
without them reads at the chance level, which the script measures by fitting
the same stem against the render's bars 5 to 12 (where nothing can match).

Two places are checked: bars 21 to 28 against the stem's same bars, and bars
13 to 20 against the stem's bars 21 to 24 twice (v2 copied everything above
3 kHz from there), the latter above 3 kHz only.
"""
import sys

import numpy as np
import scipy.signal as ss
import soundfile as sf

SR = 44100
BAR = 107980


def mono(path):
    x, sr = sf.read(path)
    if sr != SR:
        raise SystemExit(f"{path}: expected {SR} Hz, got {sr}")
    x = x.mean(1) if x.ndim > 1 else x
    return np.concatenate([x, np.zeros(max(0, 29 * BAR - len(x)))])


def bars(x, first, last):
    return x[(first - 1) * BAR: last * BAR]


def gain_db(render, whoops):
    """Least-squares gain of `whoops` inside `render`, in dB (never below -120)."""
    g = float(np.dot(render, whoops) / (np.dot(whoops, whoops) + 1e-20))
    return 20 * np.log10(max(abs(g), 1e-6))


def per_bar(render, whoops, first, n):
    return [gain_db(render[i * BAR:(i + 1) * BAR], whoops[i * BAR:(i + 1) * BAR]) for i in range(n)]


def check(render, whoops):
    hp = lambda x: ss.sosfiltfilt(ss.butter(6, 3000, "hp", fs=SR, output="sos"), x)
    w = bars(whoops, 21, 28)
    w_hi = hp(np.tile(bars(whoops, 21, 24), 2))
    return dict(
        bars_21_28=per_bar(bars(render, 21, 28), w, 21, 8),
        bars_13_20_above_3k=per_bar(hp(bars(render, 13, 20)), w_hi, 13, 8),
        chance=per_bar(bars(render, 5, 12), w, 5, 8),
        chance_above_3k=per_bar(hp(bars(render, 5, 12)), w_hi, 5, 8),
    )


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    whoops = mono(argv[1])
    for path in argv[2:]:
        r = check(mono(path), whoops)
        print(path.rsplit("/", 1)[-1])
        for key, values in r.items():
            print(f"  {key:22s} max {max(values):6.1f} dB   per bar: " + " ".join(f"{v:6.1f}" for v in values))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
