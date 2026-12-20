"""M40: numbers-only difference report, Mix7 (B) and the old GM Samgir.wav against the original, same window.

    python -m tools.m40_gm_diff [--out scratch/m40/gm_diff.json]

Window = t0 sample 647868, 4.897 s, 22050 Hz. GM/Samgir.wav is the rejected control, mono; Mix7 is stereo.
Each row is a proxy measured on the audio, not a quality claim and not what the user heard:
drums (onset F1 low <200 Hz and high >2 kHz, 40 ms tolerance), retriggers (onset pairs <60 ms apart),
bass pitch (f0 40..200 Hz, share of frames within 50 cents of the original), wrong notes (per-beat chroma
cosine, 200..2000 Hz), dynamics (50 ms RMS envelope correlation in dB and loudness range), durations
(median time for the 200..2000 Hz envelope to fall 10 dB after onsets), pan (side/mid, L/R balance),
space (median time for the >1 kHz envelope to fall 20 dB, a tail proxy).
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, stft, find_peaks

from candidates import build as b

SR = b.SR
S = b.MK2 / "scratch" / "samgir-agent"
BEAT = 60 / 98


def sig(path, start):
    sr, x = wavfile.read(path)
    assert sr == SR
    x = x.astype(np.float64) / 32768.0
    x = x[:, None].repeat(2, 1) if x.ndim == 1 else x
    return x[start:start + b.N].T  # (2, n)


def band(x, lo, hi):
    sos = butter(4, [lo, hi], "bp", fs=SR, output="sos") if lo else butter(4, hi, "lp", fs=SR, output="sos")
    return sosfiltfilt(sos, x)


def env(x, win=0.01):
    k = int(win * SR)
    return np.sqrt(np.convolve(x ** 2, np.ones(k) / k, "same"))


def onsets(x, lo, hi, thr=5.0):
    y = band(x, lo, hi) if lo else band(x, 1, hi)
    f, t, z = stft(y, SR, nperseg=256, noverlap=192)
    flux = np.maximum(np.diff(np.log1p(60 * np.abs(z)), axis=1), 0).sum(0)
    t = t[1:]
    med = np.median(flux)
    mad = np.median(np.abs(flux - med)) * 1.4826 + 1e-9
    pk, _ = find_peaks(flux, height=med + thr * mad, distance=9)
    return t[pk]


def f1(ref, est, tol=0.04):
    ref, est = list(ref), list(est)
    tp = 0
    used = set()
    for r in ref:
        c = [(abs(e - r), i) for i, e in enumerate(est) if i not in used and abs(e - r) <= tol]
        if c:
            used.add(min(c)[1])
            tp += 1
    p = tp / max(1, len(est))
    rc = tp / max(1, len(ref))
    return round(2 * p * rc / max(1e-9, p + rc), 3)


def f0_track(x, hop=0.05):
    y = band(x, 40, 200)
    n = int(0.1 * SR)
    out = []
    for i in range(0, len(y) - n, int(hop * SR)):
        s = y[i:i + n] * np.hanning(n)
        if s.std() < 1e-4:
            out.append(np.nan)
            continue
        ac = np.correlate(s, s, "full")[n - 1:]
        lo, hi = int(SR / 200), int(SR / 40)
        k = lo + int(np.argmax(ac[lo:hi]))
        out.append(SR / k)
    return np.array(out)


def cents(a, b_):
    return 1200 * np.abs(np.log2(a / b_))


def chroma_beats(x):
    y = band(x, 200, 2000)
    out = []
    n = int(BEAT * SR)
    for i in range(0, len(y) - n + 1, n):
        sp = np.abs(np.fft.rfft(y[i:i + n] * np.hanning(n), 16384)) ** 2
        fr = np.fft.rfftfreq(16384, 1 / SR)
        ok = (fr > 200) & (fr < 2000)
        pc = np.round(12 * np.log2(fr[ok] / 440) + 69).astype(int) % 12
        c = np.zeros(12)
        np.add.at(c, pc, sp[ok])
        out.append(c / (np.linalg.norm(c) + 1e-12))
    return np.array(out)


def fall_time(x, lo, hi, db, ons):
    e = 20 * np.log10(env(band(x, lo, hi), 0.01) + 1e-9)
    res = []
    for t in ons:
        i = int(t * SR)
        seg = e[i:i + int(0.6 * SR)]
        if len(seg) < 100:
            continue
        j = int(np.argmax(seg[:int(0.06 * SR)]))
        below = np.nonzero(seg[j:] < seg[j] - db)[0]
        res.append((below[0] if len(below) else len(seg) - j) / SR)
    return round(float(np.median(res)), 3) if res else None


def metrics(x, ref, ref_ons):
    m = x.mean(0)
    r = ref.mean(0)
    lo, hi = onsets(m, 0, 200), onsets(m, 2000, 9000)
    o = {}
    o["drums_low_onsets"] = len(lo)
    o["drums_high_onsets"] = len(hi)
    o["drums_low_F1"] = f1(ref_ons["lo"], lo)
    o["drums_high_F1"] = f1(ref_ons["hi"], hi)
    o["retrigger_pairs_low"] = int(np.sum(np.diff(lo) < 0.06))
    o["retrigger_pairs_high"] = int(np.sum(np.diff(hi) < 0.06))
    f, fr = f0_track(m), f0_track(r)
    ok = ~np.isnan(f) & ~np.isnan(fr)
    d = cents(f[ok], fr[ok])
    o["bass_f0_within_50c"] = round(float(np.mean(d < 50)), 3)
    o["bass_f0_within_50c_octave_folded"] = round(float(np.mean(np.minimum(d % 1200, 1200 - d % 1200) < 50)), 3)
    o["bass_f0_median_hz"] = round(float(np.nanmedian(f)), 1)
    c, cr = chroma_beats(m), chroma_beats(r)
    cos = (c * cr).sum(1)
    o["chroma_cos_per_beat"] = [round(float(v), 2) for v in cos]
    o["chroma_cos_mean"] = round(float(cos.mean()), 3)
    a, ar = 20 * np.log10(env(m, 0.05) + 1e-6), 20 * np.log10(env(r, 0.05) + 1e-6)
    o["envelope_corr_dB"] = round(float(np.corrcoef(a, ar)[0, 1]), 3)
    o["loudness_range_dB_p95_p10"] = round(float(np.percentile(a, 95) - np.percentile(a, 10)), 1)
    ons = np.sort(np.concatenate([ref_ons["lo"], ref_ons["hi"]]))
    o["fall10dB_mid_s"] = fall_time(m, 200, 2000, 10, ons)
    o["fall20dB_high_s"] = fall_time(m, 1000, 9000, 20, ons)
    mid_, side = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2
    o["side_over_mid_dB"] = round(float(20 * np.log10(np.sqrt(np.mean(side ** 2)) / np.sqrt(np.mean(mid_ ** 2)) + 1e-9)), 1)
    o["LR_rms_dB"] = round(float(20 * np.log10(np.sqrt(np.mean(x[0] ** 2)) / np.sqrt(np.mean(x[1] ** 2)))), 2)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=b.MK2 / "scratch" / "m40" / "gm_diff.json")
    a = ap.parse_args()
    orig = sig(b.MK2 / "scratch" / "m40" / "t0_22k.wav", b.START)
    mix7 = sig(S / "V7" / "Mix7.wav", 0)
    gm = sig(S / "GM" / "Samgir.wav", b.START)
    ref = orig.mean(0)
    ref_ons = {"lo": onsets(ref, 0, 200), "hi": onsets(ref, 2000, 9000)}
    # the GM render should start where the original does: best lag within +-100 ms
    c = np.correlate(band(gm.mean(0), 200, 2000), band(ref, 200, 2000), "full")
    lag = int(np.argmax(c[len(ref) - 2205:len(ref) + 2205])) - 2205 + 1
    res = {"original": metrics(orig, orig, ref_ons), "B_mix7": metrics(mix7, orig, ref_ons), "GM_samgir": metrics(gm, orig, ref_ons),
           "gm_lag_samples": lag}
    a.out.write_text(json.dumps(res, indent=1))
    for k in res["original"]:
        print(f"{k:34s}", *(str(res[n][k])[:40].ljust(42) for n in ("original", "B_mix7", "GM_samgir")))


if __name__ == "__main__":
    main()
