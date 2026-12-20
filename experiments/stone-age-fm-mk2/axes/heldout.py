"""Score chosen layers on the rest of the 19.59 s window (held out from the 4.9 s fit window).

The fit window is the first b.N samples of Mix7.wav (sample b.START of the t0 ogg). Window k is the next
b.N samples: the stem 'other' window, its basic-pitch notes (raw, from the stem's own transcription) and the
anchor RMS all come from there. The voice parameters are not re-fitted. A layer that scores much worse here
than on the fit window is fitted to those 4.9 s, not to the instrument.
"""
import numpy as np
from scipy.io import wavfile

from candidates import build as b
from candidates import search as s
from tools import crosscheck as cc

from . import params as pm
from . import scores as sc
from . import stereo

WINDOWS = (1, 2, 3)  # 19.59 s = 4 windows of 4.897 s; window 0 is the fit window


def window_notes(notes, k):
    """Notes of the whole-file transcription that start inside window k, re-based to it (seconds)."""
    lo = b.START / b.SR + k * b.SECONDS
    return [dict(n, start_s=n["start_s"] - lo) for n in notes if lo <= n["start_s"] < lo + b.SECONDS]


def whole_stem(folder):
    sr, x = wavfile.read(folder / "stems" / "other.wav")
    return stereo.resample_lr(x, sr, n=None)


def contexts(samgir, ogg, folder, ks=WINDOWS):
    """{k: (Renderer with window k's anchor, Target, notes in ticks)}."""
    stem_all = whole_stem(folder)
    tmp = b.MK2 / "scratch" / "_o_heldout.wav"
    stereo.subprocess_decode(ogg, tmp)
    orig_all = (wavfile.read(tmp)[1].astype(np.float64).T / 32768.0)
    tmp.unlink()
    all_notes = cc.load_stem_notes(folder, "other")
    mix7, air = b.read_mono(samgir / "V7" / "Mix7.wav"), b.read_mono(samgir / "V7" / "Air.wav")
    out = {}
    for k in ks:
        r = s.Renderer(samgir)
        seg = (mix7 - air)[k * b.N:(k + 1) * b.N]  # Mix7 is 4 samples short of 4 windows
        r.anchor = np.pad(seg, (0, b.N - len(seg)))
        a = b.START + k * b.N
        stem = stem_all[:, a:a + b.N]
        orig = orig_all[:, a:a + b.N]
        notes = window_notes(all_notes, k)
        out[k] = (r, sc.Target(stem, notes, rest=orig - stem), sc.to_ticks(notes))
    return out


def score(ctxs, p):
    """{k: {axis: value}} for params p on each held-out window."""
    res = {}
    for k, (r, t, notes) in ctxs.items():
        res[k], _ = sc.score_all(t, pm.heard(r, p, notes))
    return res
