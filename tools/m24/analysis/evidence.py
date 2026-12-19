"""Numbers behind the layer decomposition of the opening hits of `sabgm_t0.wav` (all `extracted` or `separated`).

    ../marinas-lab/venv/bin/python -m tools.m24.analysis.evidence [--out DIR]

Writes `evidence.json` to `scratch/m24-out/analysis/` and prints a short summary. Plots: `analysis.plots`.
Hit times are track time; the Marinas clip starts 0.089 s into the track (clip time = track time - 0.089).
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from .. import paths
from . import source as S

SR = S.SR
BANDS = [("sub", 30, 150), ("low", 250, 700), ("mid", 700, 1500), ("upper", 1500, 4000), ("air", 4000, 10000)]


def db(x):
    return 20 * np.log10(np.asarray(x) + 1e-9)


def hit_table():
    """Track-time starts of the hits found by the template, with their ncc, and the clip times of the 7 inside the clip."""
    x, sr = S.load()
    t, c = S.find_hits(x)
    keep = c > 0.7                                   # the last match (9.81 s) overlaps the flute entry (clip 9.73 s)
    on = [S.click_onset(x[:, 1], h) for h in t[keep]]
    return {"track_start_s": t[keep].tolist(), "ncc": c[keep].tolist(), "click_onset_s": on,
            "clip_onset_s": [o - paths.OFFSET_CLIP for o in on], "ncc_all": c.tolist(), "t_all": t.tolist()}


def band_levels(x, t_win, bands=BANDS, sr=SR, step=0.005, n=30):
    """dB rms per 5 ms step (n steps from t_win) of each band, per channel (L, R). Shows layer timing and panning."""
    out = {}
    i0 = int(t_win * sr)
    w = int(step * sr)
    for ch, name in ((0, "L"), (1, "R")):
        for b, lo, hi in bands:
            s = S.bandpass(x[:, ch], lo, hi, sr) if b != "sub" else S.lowpass(x[:, ch], hi, sr)
            out[f"{name}.{b}"] = [round(float(db(np.sqrt(np.mean(s[i0 + k * w:i0 + (k + 1) * w] ** 2)))), 1) for k in range(n)]
    return out


def sub_track(x, t0, sr=SR):
    """Narrow-band fit (50 to 110 Hz, 0.5 Hz grid) of the bass tone from 30 to 90 ms after t0, on the mid signal."""
    m = x.mean(1)
    i = int(round(t0 * sr)) + int(0.03 * sr)
    seg = m[i:i + int(0.06 * sr)]
    t = np.arange(len(seg)) / sr
    best = max((abs(np.sum(seg * np.exp(-2j * np.pi * f * t))) * 2 / len(seg), f) for f in np.arange(50, 110, 0.5))
    return {"amp": float(best[0]), "db": float(db(best[0])), "f_hz": float(best[1])}


def hit_gains(x, starts, sr=SR, n_ms=60):
    """Least-squares gain of each hit against hit 1, per band, and the ncc, on the right channel."""
    n = int(n_ms / 1000 * sr)
    bands = [("250-700", 250, 700), ("700-1500", 700, 1500), ("1500-4000", 1500, 4000), ("4000-10000", 4000, 10000)]
    res = {}
    for name, lo, hi in bands:
        s = S.bandpass(x[:, 1], lo, hi, sr)
        t = s[int(round(starts[0] * sr)):][:n]
        g, c = [], []
        for h in starts:
            seg = s[int(round(h * sr)):][:n]
            g.append(float(db((seg @ t) / (t @ t) if (seg @ t) > 0 else 1e-6)))
            c.append(float((seg @ t) / np.sqrt((seg @ seg) * (t @ t) + 1e-18)))
        res[name] = {"gain_db": [round(v, 1) for v in g], "ncc": [round(v, 2) for v in c]}
    return res


def decay_rate(x, start, lo, hi, sr=SR, t_lo=0.006, t_hi=0.07):
    """dB per ms (negative = decaying) of the band's amplitude envelope, from a log-linear fit over [t_lo, t_hi]."""
    from scipy.signal import hilbert
    s = np.abs(hilbert(S.bandpass(x[:, 1], lo, hi, sr)))
    i = int(round(start * sr))
    t = np.arange(int(t_lo * sr), int(t_hi * sr)) / sr
    y = db(np.convolve(s[i:i + int(t_hi * sr) + 50], np.ones(11) / 11, "same")[int(t_lo * sr):int(t_hi * sr)])
    return float(np.polyfit(t * 1000, y, 1)[0])


def low_band_at(x, t, sr=SR, dur=0.1):
    """dB rms below 150 Hz (mid signal) and above 300 Hz (right channel) over `dur` after t."""
    lo = S.bandpass(x.mean(1), 40, 150, sr)
    hi = S.hp(x[:, 1], 300, sr)
    i = int(round(t * sr))
    j = i + int(dur * sr)
    return float(db(np.sqrt(np.mean(lo[i:j] ** 2)))), float(db(np.sqrt(np.mean(hi[i:j] ** 2))))


def clean_copies(sr=SR):
    """`sabgm_t1` template matches: below-150 Hz level at each, to separate the percussion sample from the bass voice."""
    x1, _ = S.load("sabgm_t1.wav")
    t, c = S.find_hits(x1, t_max=70, height=0.7, tpl=S.first_hit_template())
    rows = [{"t": float(a), "ncc": float(b), "low_db": low_band_at(x1, a)[0], "high_db": low_band_at(x1, a)[1]} for a, b in zip(t, c)]
    return rows


def gate_times(x, t0, sr=SR):
    """When the hit's partials and band envelopes fall 12 dB below their level 60 ms in, measured after the click onset
    (the sample is cut off hard, see the report)."""
    from scipy.signal import hilbert
    out = {}
    i = int(round(t0 * sr))
    for f, bw in [(589, 40), (887, 50)]:
        e = db(np.abs(hilbert(S.bandpass(x[:, 1], f - bw, f + bw, sr))))
        e = np.convolve(e, np.ones(int(0.002 * sr)) / int(0.002 * sr), "same")[i:i + int(0.16 * sr)]
        ref = e[int(0.06 * sr)]
        k = np.where(e[int(0.06 * sr):] < ref - 12)[0]
        out[f"{f}Hz"] = float((int(0.06 * sr) + k[0]) / sr * 1000) if len(k) else None
    return out


def partials(x, t0, sr=SR):
    """Spectral peaks of the mid signal around a hit, at several ms after t0 (20 ms Hann window, 8192 FFT)."""
    from scipy.signal import find_peaks, stft
    m = x.mean(1)[:int((t0 + 0.2) * sr)]
    f, t, Z = stft(m, sr, nperseg=441, noverlap=441 - 44, nfft=8192, window="hann")
    A = db(2 * np.abs(Z))
    out = {}
    for ms in (30, 50, 70, 90):
        j = int(np.argmin(abs(t - (t0 + ms / 1000))))
        sel = (f > 100) & (f < 3000)
        pk, _ = find_peaks(A[sel, j], height=-48, distance=40)
        out[str(ms)] = [[round(float(f[sel][k]), 1), round(float(A[sel, j][k]), 1)] for k in pk]
    return out


def build():
    x, sr = S.load()
    ht = hit_table()
    starts = ht["track_start_s"]
    onset = ht["click_onset_s"]
    ev = {"hits": ht, "bands_hit1": band_levels(x, starts[0]), "partials_hit1": partials(x, onset[0])}
    ev["sub_per_hit"] = [sub_track(x, h) for h in starts]
    ev["gains"] = hit_gains(x, starts)
    ev["decay_db_per_ms"] = {f"{lo}-{hi}": [round(decay_rate(x, h, lo, hi), 2) for h in starts]
                             for lo, hi in ((250, 700), (700, 1500), (1500, 4000), (4000, 10000))}
    ev["gate_ms_after_window_start"] = gate_times(x, starts[0])
    ev["lowband_vs_highband_t0"] = [dict(zip(("low_db", "high_db"), low_band_at(x, h))) for h in starts]
    ev["t1_copies"] = clean_copies()
    L = S.bandpass(x[:, 0], 300, 10000, sr)
    R = S.bandpass(x[:, 1], 300, 10000, sr)
    i = int(starts[0] * sr)
    ev["pan_hit1_300up"] = {"L_rms": float(np.sqrt(np.mean(L[i:i + 2205] ** 2))), "R_rms": float(np.sqrt(np.mean(R[i:i + 2205] ** 2)))}
    return ev


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(paths.out_root() / "analysis"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ev = build()
    (out / "evidence.json").write_text(json.dumps(ev, indent=1))
    print("hits (track s):", [round(v, 3) for v in ev["hits"]["track_start_s"]])
    print("clip times    :", [round(v, 3) for v in ev["hits"]["clip_onset_s"]])
    for k, v in ev["gains"].items():
        print(k, v["gain_db"])
    print("sub Hz:", [s["f_hz"] for s in ev["sub_per_hit"]], "dB:", [round(s["db"], 1) for s in ev["sub_per_hit"]])
    print("gate ms:", ev["gate_ms_after_window_start"])


if __name__ == "__main__":
    main()
