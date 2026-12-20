"""M40: per-beat check of the V7 Mix7.mid Air and Dry notes against the original, flags only (nothing deleted).

    python -m tools.m40_midi_check [--out scratch/m40/midi_check.json]

For every Air and Dry note in the t0 window (8 beats, 98 BPM, 960 ticks per beat): onset, duration, velocity,
pitch, a 0..1 confidence and the evidence behind it, measured on the mid channel of the original. Hands and
Low are listed as triggers (their key is a pad slot, not a pitch). Flags:
  octave-pair      a +-12 partner sounds at the same onset in this MIDI (Dry 53/65, 55/67 ...)
  octave-ambiguous the original has f0/2 or 2*f0 stronger than f0 in the note span
  harmonic-note    note 12/19/24 semitones above a simultaneous lower note, and the lower note's harmonic
                   would sit on it (a partial may have been written down as its own note)
  weak-onset       no onset flux peak above 3 robust sigmas within -30..+40 ms
  weak-pitch       f0 less than 6 dB above the local spectral floor in the note span
  tail-overlap     the same pitch is struck again before this note's measured tail has decayed
  never-alone      this pitch occurs in the whole MIDI only together with an octave partner
Confidence = mean of onset score and pitch score (each clipped to 0..1), minus 0.15 per flag, floor 0.
A Hands/Low trigger within 30 ms is listed in the evidence only (it is true for most onsets, so it is not a flag).
These are proxies for ranking attention, not truth about the performance.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import stft

from candidates import build as b

SAMGIR = b.MK2 / "scratch" / "samgir-agent"
TPB = 960
SR = b.SR


def hz(k):
    return 440.0 * 2 ** ((k - 69) / 12)


def load_mid():
    tr = b.midi_tracks(SAMGIR / "V7" / "Mix7.mid")
    return {n: b.midi_notes(tr[i]) for i, n in enumerate(["meta", "Air", "Dry", "Hands", "Low"]) if i}


def load_original():
    sr, x = wavfile.read(b.MK2 / "scratch" / "m40" / "t0_22k.wav")
    assert sr == SR
    return x.astype(np.float64).mean(1) / 32768.0


def peak_db(freqs, mag, f, cents=35):
    lo, hi = f * 2 ** (-cents / 1200), f * 2 ** (cents / 1200)
    m = mag[(freqs >= lo) & (freqs <= hi)]
    return 20 * np.log10(m.max() + 1e-12) if len(m) else -240.0


def floor_db(freqs, mag, f):
    sel = (freqs >= f * 0.7) & (freqs <= f * 1.4) & ~((freqs >= f * 2 ** (-1 / 12)) & (freqs <= f * 2 ** (1 / 12)))
    return 20 * np.log10(np.median(mag[sel]) + 1e-12) if sel.any() else -240.0


def spectrum(x, t0, dur, nfft=16384):
    i = int((t0 + 0.02) * SR)
    n = int(min(max(dur, 0.12), 0.35) * SR)
    seg = x[i:i + n] * np.hanning(n)
    mag = np.abs(np.fft.rfft(seg, nfft))
    return np.fft.rfftfreq(nfft, 1 / SR), mag


def flux_series(x):
    f, t, z = stft(x, SR, nperseg=512, noverlap=384)
    sel = (f >= 150) & (f <= 6000)
    lm = np.log1p(40 * np.abs(z[sel]))
    flux = np.maximum(np.diff(lm, axis=1), 0).sum(0)
    return t[1:], flux


def check():
    mid = load_mid()
    x = load_original()
    off = b.START / SR
    tps = b.TICKS_PER_SEC
    nbeats = 8
    win_ticks = nbeats * TPB
    t_fl, fl = flux_series(x[b.START - SR:b.START + b.N])
    t_fl = t_fl - 1.0
    inwin = (t_fl >= 0) & (t_fl <= b.N / SR)
    med = np.median(fl[inwin])
    mad = np.median(np.abs(fl[inwin] - med)) * 1.4826 + 1e-9
    triggers = sorted([(t / tps, k, n) for n in ("Hands", "Low") for t, k, d, v in mid[n] if t < win_ticks])
    # whole-MIDI pairing statistics (outside the window too): which pitches ever sound without an octave partner
    stats = {}
    for name in ("Air", "Dry"):
        by_t = defaultdict(set)
        for t, k, d, v in mid[name]:
            by_t[t].add(k)
        alone, paired = Counter(), Counter()
        for t, ks in by_t.items():
            for k in ks:
                (paired if any(abs(k - j) == 12 for j in ks) else alone)[k] += 1
        stats[name] = (alone, paired)
    rows = []
    for name in ("Air", "Dry"):
        notes = [n for n in mid[name] if n[0] < win_ticks]
        starts = defaultdict(set)
        for t, k, d, v in mid[name]:
            starts[t].add(k)
        for t, k, d, v in sorted(notes):
            on, dur = t / tps, d / tps
            gt = off + on
            f0 = hz(k)
            freqs, mag = spectrum(x, gt, dur)
            p0 = peak_db(freqs, mag, f0)
            fl_db = floor_db(freqs, mag, f0)
            plo, phi = peak_db(freqs, mag, f0 / 2), peak_db(freqs, mag, f0 * 2)
            p3 = peak_db(freqs, mag, f0 * 3)
            prom = p0 - fl_db
            w = (t_fl >= on - 0.03) & (t_fl <= on + 0.04)
            onset_z = float((fl[w].max() - med) / mad) if w.any() else 0.0
            # tail: level at f0 in 100 ms after the note off vs during the note
            fa, ma = spectrum(x, gt + dur + 0.02 - 0.02, 0.1)
            tail_db = peak_db(fa, ma, f0) - p0
            partners = sorted(j for j in starts[t] if j != k and (k - j) in (12, 19, 24))
            octpart = sorted(j for j in starts[t] if abs(j - k) == 12)
            nxt = [t2 for t2, k2, d2, v2 in mid[name] if k2 == k and t2 > t]
            gap = (min(nxt) - t) / tps if nxt else None
            near = [(abs(tt - on) * 1000, kk, nn) for tt, kk, nn in triggers if abs(tt - on) <= 0.03]
            flags, ev = [], []
            if octpart:
                flags.append("octave-pair")
            if phi - p0 > 0 or plo - p0 > 0:
                flags.append("octave-ambiguous")
            if partners:
                flags.append("harmonic-note")
            if onset_z < 3:
                flags.append("weak-onset")
            if prom < 6:
                flags.append("weak-pitch")
            if gap is not None and gap < 0.4 and tail_db > -12:
                flags.append("tail-overlap")
            al, pa = stats[name]
            if name == "Dry" and pa[k] and not al[k]:
                flags.append("never-alone")
            ev.append(f"onset flux {onset_z:.1f} sigma")
            ev.append(f"f0 {f0:.0f} Hz +{prom:.0f} dB over floor")
            ev.append(f"-1oct {plo - p0:+.0f} dB, +1oct {phi - p0:+.0f} dB, 3f0 {p3 - p0:+.0f} dB (vs f0)")
            ev.append(f"tail after off {tail_db:+.0f} dB")
            if octpart:
                ev.append("octave partner at same onset: " + "/".join(map(str, octpart)))
            if partners:
                ev.append("sits 12/19/24 above " + "/".join(map(str, partners)))
            if near:
                ev.append("drum trigger within 30 ms: " + ", ".join(f"{n} {kk} ({ms:.0f} ms)" for ms, kk, n in near))
            if gap is not None:
                ev.append(f"same pitch again after {gap:.2f} s")
            ev.append(f"pitch seen alone {al[k]}x, with octave partner {pa[k]}x in the whole MIDI" if name == "Dry" else "")
            score = np.mean([min(1, onset_z / 8), min(1, prom / 20)]) - 0.15 * len(flags)
            beat = t / TPB
            rows.append(dict(layer=name, beat=int(beat) + 1, beat_pos=round(beat - int(beat), 3), tick=t,
                             onset_s=round(on, 3), dur_s=round(dur, 3), vel=v, pitch=k, confidence=round(float(max(0, score)), 2),
                             flags=flags, evidence="; ".join(e for e in ev if e)))
    trig = [dict(layer=n, beat=int(t * tps / TPB) + 1, beat_pos=round(t * tps / TPB % 1, 3), onset_s=round(t, 3), key=k, vel=v)
            for n in ("Hands", "Low") for t, k, d, v in mid[n] if t < win_ticks for t in [t / tps] if False]
    trig = []
    for n in ("Hands", "Low"):
        for t, k, d, v in mid[n]:
            if t < win_ticks:
                trig.append(dict(layer=n, beat=int(t / TPB) + 1, beat_pos=round(t / TPB % 1, 3), onset_s=round(t / tps, 3),
                                 key=k, vel=v))
    rows.sort(key=lambda r: (r["tick"], r["layer"], r["pitch"]))
    trig.sort(key=lambda r: r["onset_s"])
    return dict(notes=rows, triggers=trig, nbeats=nbeats)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=b.MK2 / "scratch" / "m40" / "midi_check.json")
    a = ap.parse_args()
    res = check()
    a.out.write_text(json.dumps(res, indent=1))
    fl = [r for r in res["notes"] if r["flags"]]
    print(len(res["notes"]), "notes,", len(fl), "flagged;", Counter(f for r in fl for f in r["flags"]))


if __name__ == "__main__":
    main()
