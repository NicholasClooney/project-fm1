"""Find where each drum sound of t1 strikes, from onsets in the original, and write a pattern file.

    python -I tools/t1_drums_onsets.py <target.wav> <classes.json> <out pattern.json>
                                       [--floor-db 14] [--bars 1-28] [--skip names] [--show bars]

Every class has a reference: what its first catalogued hit adds to the
spectrum in the first 45 ms, inside the class's band (the spectrum just
after the step minus the spectrum just before it). For each 16th step of
t1's grid the same "what was added" spectrum is explained as a sum of the
references (non-negative least squares). A class strikes on a step when its
share is within --floor-db of its catalogued hit. The references come from
the original, not from our voices, so a poor voice cannot move the pattern.
The pattern file lists the steps per bar; t1_drums_transcribe.py then fits
loudness on them only. See docs/research/t1-synth-drums.md.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.optimize import nnls

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_drums_lib as lib

NFFT, NMEL = 4096, 240
AFTER = 0.045  # seconds after a step that count as the strike
BEFORE = 0.030  # seconds before it that count as what was already sounding
LEAD = 0.004  # the strike may begin this early


def magnitude(mono, start, seconds):
    """Fine-band magnitude spectrum of mono[start : start + seconds]."""
    n = int(seconds * lib.SR)
    seg = mono[max(start, 0):max(start + n, 0)]  # before the file starts there is silence
    m, _ = lib.mel_matrix(NFFT, NMEL)
    if len(seg) < 32:
        return np.zeros(NMEL)
    spectrum = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), NFFT)) ** 2 / len(seg)
    return np.sqrt(m @ spectrum)


def added(mono, bar, step, delay=0.0, after=AFTER):
    """What a strike adds: spectrum after it minus spectrum before it, never negative.

    delay moves the strike that many seconds after the step (strokes of a roll).
    """
    at = lib.hit_pos(bar, step) + int((delay - LEAD) * lib.SR)
    return np.maximum(magnitude(mono, at, after) - magnitude(mono, at - int(BEFORE * lib.SR), BEFORE), 0)


def reference(cls, mono):
    """The class's catalogued hit as an added spectrum, zero outside the class's band."""
    hit = cls["hits"][0]
    ref = added(mono, hit["bar"], hit["step"], cls.get("delay", 0.0), cls.get("window", AFTER))
    ref[~lib.band_rows(NFFT, hit.get("lo", cls["lo"]), hit.get("hi", cls["hi"]), NMEL)] = 0
    return ref


def shares(mono, refs, first_bar, last_bar, delays=None, windows=None):
    """Array (bars, 16, classes): each class's share of every step, 1.0 = as loud as its catalogued hit."""
    delays = delays or [0.0] * len(refs)
    windows = windows or [AFTER] * len(refs)
    out = np.zeros((last_bar - first_bar + 1, 16, len(refs)))
    on_step = [k for k, d in enumerate(delays) if not d]
    a = np.array([refs[k] for k in on_step]).T
    for bar in range(first_bar, last_bar + 1):
        for step in range(16):
            out[bar - first_bar, step, on_step], _ = nnls(a, added(mono, bar, step))
            for k, d in enumerate(delays):
                if d:  # a later stroke is compared with its own reference alone, in a short window
                    got = added(mono, bar, step, d, windows[k])
                    out[bar - first_bar, step, k] = float(refs[k] @ got / (refs[k] @ refs[k] + 1e-20))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("classes")
    ap.add_argument("out")
    ap.add_argument("--floor-db", type=float, default=14.0)
    ap.add_argument("--bars", default="1-28")
    ap.add_argument("--skip", default="", help="classes left out of the pattern file (still used as references)")
    ap.add_argument("--show", help="bars to print, e.g. 1,2,21")
    a = ap.parse_args()
    first_bar, last_bar = (int(v) for v in a.bars.split("-"))
    y, sr = sf.read(a.target)
    assert sr == lib.SR
    mono = y.mean(1)
    classes = json.loads(Path(a.classes).read_text())["classes"]
    share = shares(mono, [reference(c, mono) for c in classes], first_bar, last_bar,
                   [c.get("delay", 0.0) for c in classes], [c.get("window", AFTER) for c in classes])
    voices = {}
    for k, cls in enumerate(classes):
        floor = 10 ** (-cls.get("floor_db", a.floor_db) / 20)
        hit = share[:, :, k] >= floor
        if cls["name"] not in a.skip.split(","):
            voices[cls["name"]] = [dict(bars=[first_bar + b, first_bar + b], steps=[[int(s) for s in np.flatnonzero(hit[b])]])
                                   for b in range(len(hit)) if hit[b].any()]
        print(f"{cls['name']:9s} {int(hit.sum()):4d} strikes")
        for bar in ([int(v) for v in a.show.split(",")] if a.show else []):
            row = share[bar - first_bar, :, k]
            print(f"   bar {bar:2d} " + " ".join("%2d" % min(99, round(10 * v)) if v >= floor else " ." for v in row))
    Path(a.out).write_text(json.dumps(dict(source="onsets detected by t1_drums_onsets.py", floor_db=a.floor_db, voices=voices)) + "\n")


if __name__ == "__main__":
    main()
