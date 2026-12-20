"""Dry voice fit from partial tracks: the level of partials 1, 2, 3, 4, 6, 8 over time and their detune.

For a single dry note (one of the averaged single-note targets, see docs/technical/timbre-targets.md, or a rendered note) the track is, per partial, the level in dB
at fixed times after the onset (attack and decay show as the shape over time) relative to the loudest
partial-time cell, plus the partial's frequency offset in cents from h x f0 relative to the fundamental's
(detune and inharmonicity). The distance is the mean abs dB difference over cells the target actually has
(within RANGE_DB of its peak), plus CENTS_DB dB per cent of detune error. Level, ratios and envelope of the
voice are therefore fitted from the dry note before any space is added.
"""
import numpy as np

from candidates import build as b

from . import scores as sc

PARTIALS = (1, 2, 3, 4, 6, 8)
TIMES = (0.02, 0.05, 0.1, 0.18, 0.28, 0.4)  # s after the onset
RANGE_DB = 45.0
CENTS_DB = 0.2   # dB per cent of detune error
HALF_BAND = 0.5 / 12  # octaves: a partial's band is +-50 cents


def tracks(x, pitch, onset_s):
    """(levels dB (len(PARTIALS), len(TIMES)), cents offsets (len(PARTIALS))) of mono x."""
    _, t, p = sc.spec_db(x)
    f0 = sc.midi_hz(pitch)
    lev = np.full((len(PARTIALS), len(TIMES)), -200.0)
    cents, band_power = np.zeros(len(PARTIALS)), np.zeros(len(PARTIALS))
    frames = np.nonzero((t >= onset_s + 0.05) & (t <= onset_s + 0.4))[0]
    for i, h in enumerate(PARTIALS):
        fc = f0 * h
        if fc * 2 ** HALF_BAND >= b.SR / 2:
            continue
        sel = np.nonzero((sc.FREQS >= fc * 2 ** -HALF_BAND) & (sc.FREQS <= fc * 2 ** HALF_BAND))[0]
        if len(sel) == 0:
            continue
        for j, tt in enumerate(TIMES):
            k = int(np.argmin(np.abs(t - (onset_s + tt))))
            lev[i, j] = 10 * np.log10(p[k, sel].sum() + 1e-12)
        if len(frames):  # power-weighted centre frequency of the band over the steady part
            w = p[np.ix_(frames, sel)].sum(0)
            band_power[i] = w.sum()
            if w.sum() > 0:
                cents[i] = 1200 * np.log2(float((sc.FREQS[sel] * w).sum() / w.sum()) / fc)
    weak = band_power < band_power.max() * 10 ** (-RANGE_DB / 10)
    cents[weak] = 0.0  # no partial there: no detune to read
    lev = lev - lev.max()
    return lev, cents - cents[0]


def distance(target, cand):
    """target, cand: results of tracks(). Mean abs dB over the target's valid cells plus the detune term."""
    (lt, ct), (lc, cc) = target, cand
    ok = lt > -RANGE_DB
    if not ok.any():
        return float("nan")
    db = float(np.abs(np.maximum(lc, -RANGE_DB - 10)[ok] - lt[ok]).mean())
    have = ok.any(1)
    have[0] = False  # the fundamental is the reference
    cents = float(np.abs(cc[have] - ct[have]).mean()) if have.any() else 0.0
    return db + CENTS_DB * cents
