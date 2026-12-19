"""Estimate layer parameters from the extracted first hit (analysis side; `layers.py` never sees the audio).

    ../marinas-lab/venv/bin/python -m tools.m24.synth.fit [--out DIR]

Order: sub (waveform fit on the below-150 Hz part), body (heterodyne tracks of the partials), then click and
noise (two-exponential fit of the band amplitude tracks above the partials). Writes `click.json`, `noise.json`,
`body.json`, `sub.json` and `fit-report.json`. The result is a starting point to edit by hand and to judge by ear.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares, nnls
from scipy.signal import find_peaks, stft

from ..analysis import source as S
from . import layers as L

SR = S.SR
PRE = 0.02          # seconds kept before the click onset
LEN = 0.16          # seconds of hit analysed from the onset


def reference(name="sabgm_t0.wav", start=S.FIRST_HIT):
    """Mono (L+R)/2 of one hit, index `i_on` is the click onset. Returns (signal, i_on, onset_s)."""
    x, sr = S.load(name)
    m = x.mean(1)
    t_on = S.click_onset(m, start)
    i_abs = int(round(t_on * sr))
    i0 = max(0, i_abs - int(PRE * sr))      # the first hit starts 16 ms into the file
    seg = m[i0:i_abs + int(LEN * sr)]
    return seg, i_abs - i0, t_on


def _tt(n, i_on, sr=SR):
    return (np.arange(n) - i_on) / sr


# ---------------------------------------------------------------- sub

SUB_KEYS = ["f0", "f1", "glide_ms", "db", "t_on_ms", "rise_ms", "hold_ms", "fall_ms", "phase", "h2_db", "h2_phase"]


def fit_sub(seg, i_on, sr=SR, window=(-0.016, 0.125)):
    low = S.lowpass(seg, 150, sr)
    t = _tt(len(seg), i_on, sr)
    m = (t >= window[0]) & (t <= window[1])
    n = len(seg)

    # render_sub's time zero is the click onset: build it on this segment's own time axis
    def model_shifted(v):
        p = dict(zip(SUB_KEYS, v))
        tt = t
        f = p["f1"] + (p["f0"] - p["f1"]) * np.exp(-np.maximum(tt - p["t_on_ms"] * 1e-3, 0) / (p["glide_ms"] * 1e-3))
        ph = 2 * np.pi * np.cumsum(f) / sr + p["phase"]
        t_on = p["t_on_ms"] * 1e-3
        env = L.rise(tt, t_on, p["rise_ms"] * 1e-3) * (1 - L.rise(tt, t_on + (p["rise_ms"] + p["hold_ms"]) * 1e-3, p["fall_ms"] * 1e-3))
        return 10 ** (p["db"] / 20) * env * (np.sin(ph) + 10 ** (p["h2_db"] / 20) * np.sin(2 * ph + p["h2_phase"]))

    lo = [60, 60, 3, -30, -20, 1, 10, 1, -np.pi, -60, -np.pi]
    hi = [67, 67, 300, 0, 10, 60, 120, 40, np.pi, -10, np.pi]
    best = None
    for f0, ph in [(63, 0.0), (63, 2.0), (63, -2.0), (65, 1.0)]:
        v0 = [f0, 63, 40, -8, -12, 30, 40, 30, ph, -28, 0.0]
        r = least_squares(lambda v: (model_shifted(v) - low)[m], v0, bounds=(lo, hi), x_scale=[5, 5, 20, 3, 3, 5, 20, 3, 1, 10, 1])
        if best is None or r.cost < best.cost:
            best = r
    p = dict(zip(SUB_KEYS, [float(v) for v in best.x]))
    err = float(np.sqrt(np.mean((model_shifted(best.x) - low)[m] ** 2)) / np.sqrt(np.mean(low[m] ** 2)))
    return p, {"rel_rms_error": err}


# ---------------------------------------------------------------- body

def partial_peaks(seg, i_on, sr=SR, win=(0.008, 0.05), fmin=200, fmax=3000, floor_db=-46):
    """Peak frequencies of the hit between `win` seconds after the onset (long Hann window, zero padded)."""
    a, b = i_on + int(win[0] * sr), i_on + int(win[1] * sr)
    w = np.hanning(b - a)
    nfft = 1 << 15
    sp = np.abs(np.fft.rfft(seg[a:b] * w, nfft)) * 2 / w.sum()
    f = np.fft.rfftfreq(nfft, 1 / sr)
    db = 20 * np.log10(sp + 1e-9)
    m = (f > fmin) & (f < fmax)
    pk, _ = find_peaks(db[m], height=floor_db, distance=int(35 / (f[1] - f[0])))
    return [(float(f[m][k]), float(db[m][k])) for k in pk]


def heterodyne(seg, f, sr=SR, bw=70.0):
    """Complex envelope z(t) of the partial at f: x e^{-j 2 pi f t}, low-passed (zero phase) at bw Hz."""
    t = np.arange(len(seg)) / sr
    z = seg * np.exp(-2j * np.pi * f * t)
    from scipy.signal import butter, sosfiltfilt
    sos = butter(4, bw / (sr / 2), "low", output="sos")
    return sosfiltfilt(sos, z.real) + 1j * sosfiltfilt(sos, z.imag)


def refine_freq(seg, i_on, f, sr=SR, win=(0.012, 0.045)):
    a, b = i_on + int(win[0] * sr), i_on + int(win[1] * sr)
    t = np.arange(a, b) / sr
    w = np.hanning(b - a)
    grid = np.arange(f - 10, f + 10, 0.1)
    s = [abs(np.sum(seg[a:b] * w * np.exp(-2j * np.pi * g * t))) for g in grid]
    return float(grid[int(np.argmax(s))])


def fit_mode(seg, i_on, f, sr=SR, t_lo=0.004, t_hi=0.1, floor_db=-60):
    """Fit amplitude (dB), tau (ms), shape (stretch) of exp(-(t/tau)^shape) to the partial's envelope."""
    z = heterodyne(seg, f, sr)
    t = _tt(len(seg), i_on, sr)
    amp_db = 20 * np.log10(2 * np.abs(z) + 1e-9)
    m = (t >= t_lo) & (t <= t_hi) & (amp_db > floor_db)
    if m.sum() < 10:
        return None
    tm, am = t[m], amp_db[m]

    def res(v):
        db, tau, sh = v
        return db - 8.686 * (tm / (tau * 1e-3)) ** sh - am

    r = least_squares(res, [am.max(), 30.0, 1.0], bounds=([-80, 2.0, 0.8], [0, 400.0, 3.0]))
    db, tau, sh = [float(v) for v in r.x]
    i = int(np.argmin(abs(t - 0.008)))
    # x = A sin(2 pi f clock + phi_c) gives z = -j A/2 e^{j phi_c}; render_body uses the onset clock t = clock - i_on/sr
    phase = float((np.angle(z[i]) + np.pi / 2 + 2 * np.pi * f * i_on / sr) % (2 * np.pi))
    return {"f": round(f, 2), "db": round(db, 2), "tau_ms": round(tau, 2), "shape": round(sh, 2), "rise_ms": 1.0,
            "phase": round(phase, 3), "rms_db_err": float(np.sqrt(np.mean(r.fun ** 2)))}


def harmonic_fit(freqs, lo=100, hi=220):
    """Best fundamental f0 (Hz) such that each partial is near an integer multiple; returns (f0, per-partial ratio error in %)."""
    best = None
    for f0 in np.arange(lo, hi, 0.1):
        k = np.maximum(np.round(np.array(freqs) / f0), 1)
        e = np.abs(np.array(freqs) / (k * f0) - 1)
        s = float(np.sqrt(np.mean(e ** 2)))
        if best is None or s < best[0]:
            best = (s, f0, k, e)
    s, f0, k, e = best
    return float(f0), [int(v) for v in k], [round(float(v) * 100, 2) for v in e]


def fit_body(seg, i_on, sr=SR, max_modes=10, floor_db=-46, fmin=500):
    """Ring partials above `fmin`. Below it the energy is a short low burst (the 350 Hz noise node), not a tone."""
    modes = []
    for f, _ in partial_peaks(seg, i_on, sr, fmin=fmin, floor_db=floor_db)[:40]:
        f = refine_freq(seg, i_on, f, sr)
        m = fit_mode(seg, i_on, f, sr)
        if m and m["db"] > floor_db + 6:
            modes.append(m)
    modes = sorted(modes, key=lambda m: -m["db"])[:max_modes]
    modes = sorted(modes, key=lambda m: m["f"])
    return modes


# ---------------------------------------------------------------- click and noise

NODES = [350, 650, 1000, 1500, 2200, 3200, 4600, 6500, 9000]
CLICK_FROM = 2200          # nodes at or above this get a click component
SMOOTH_MS = {350: 6.0, 650: 5.0, 1000: 3.0, 1500: 2.0, 2200: 1.2, 3200: 0.7, 4600: 0.6, 6500: 0.6, 9000: 0.6}
T_MAX = {350: 0.04, 650: 0.06}     # low nodes are only trusted early: the bass harmonics leak in later


def band_env(sig, nodes, smooth_ms, sr=SR, n_fft=None):
    """Per node: rms envelope of the band-limited signal (same partition as the synth), boxcar smoothed."""
    n = len(sig)
    n_fft = n_fft or n
    f = np.fft.rfftfreq(n_fft, 1 / sr)
    w = L.band_weights(f, nodes) * ((f <= 10500) & (f >= 150))
    spec = np.fft.rfft(sig, n_fft)
    out = []
    for k, node in enumerate(nodes):
        b = np.fft.irfft(spec * w[k], n_fft)[:n]
        m = max(1, int(round(smooth_ms[node] * 1e-3 * sr)))
        out.append(np.sqrt(np.convolve(b * b, np.ones(m) / m, "same")))
    return np.array(out)


def unit_noise_std(nodes, sr=SR):
    """Band std of unit white noise through the same partition: converts band rms to a synth `db`."""
    wn = np.random.default_rng(5).standard_normal(1 << 16)
    f = np.fft.rfftfreq(len(wn), 1 / sr)
    w = L.band_weights(f, nodes) * ((f <= 10500) & (f >= 150))
    spec = np.fft.rfft(wn)
    return np.array([np.std(np.fft.irfft(spec * w[k], len(wn))) for k in range(len(nodes))])


def fit_click_noise(seg, i_on, body_sig, sr=SR, t_max=0.07):
    """Two-exponential fit of each band's rms track: click (shared fast tau, nodes from 2.2 kHz) plus noise (own tau).
    Body partials and the post-gate floor enter as fixed powers. Returns (click_params, noise_params, report)."""
    nodes = NODES
    sd = unit_noise_std(nodes, sr)
    ref = band_env(seg, nodes, SMOOTH_MS, sr) / sd[:, None]
    bod = band_env(body_sig, nodes, SMOOTH_MS, sr) / sd[:, None]
    t = (np.arange(len(seg)) - i_on) / sr
    gate = (t > 0.109) & (t < 0.122)
    floor = np.sqrt(np.mean(ref[:, gate] ** 2, axis=1))
    hi = [k for k, f in enumerate(nodes) if f >= CLICK_FROM]
    nn = len(nodes)

    def unpack(v):
        return v[0], dict(zip(hi, v[1:1 + len(hi)])), v[1 + len(hi):1 + len(hi) + nn], v[1 + len(hi) + nn:]

    def resid(v):
        tau_c, c, n, tn = unpack(v)
        r = []
        for k, f in enumerate(nodes):
            m = (t >= SMOOTH_MS[f] * 1e-3) & (t <= T_MAX.get(f, t_max))
            y = n[k] * np.exp(-t[m] / (tn[k] * 1e-3))
            if k in c:
                y = y + c[k] * np.exp(-t[m] / (tau_c * 1e-3))
            y2 = y ** 2 + bod[k, m] ** 2 + floor[k] ** 2
            r.append(0.5 * (np.log(y2) - np.log(ref[k, m] ** 2 + 1e-12)))
        return np.concatenate(r)

    v0 = [1.5] + [0.1] * len(hi) + [0.05] * nn + [10.0] * nn
    lb = [0.8] + [0] * len(hi) + [0] * nn + [2.0] * nn
    ub = [6.0] + [3] * len(hi) + [3] * nn + [60.0] * nn
    r = least_squares(resid, v0, bounds=(lb, ub))
    tau_c, c, n, tn = unpack(r.x)
    db = lambda a: round(20 * np.log10(max(a, 1e-6)), 2)
    click = {"layer": "click", "seed": 11, "rise_ms": 0.2, "fmax": 10500,
             "bands": [{"f": nodes[k], "db": db(c[k]), "tau_ms": round(tau_c, 2)} for k in hi]}
    noise = {"layer": "noise", "seed": 23, "rise_ms": 1.0, "fmax": 10500, "end_ms": 100.0, "end_fade_ms": 6.0,
             "bands": [{"f": nodes[k], "db": db(n[k]), "tau_ms": round(tn[k], 2)} for k in range(nn)]}
    rep = {"rms_log_error": float(np.sqrt(np.mean(r.fun ** 2))), "floor_amp": {int(nodes[k]): float(floor[k]) for k in range(nn)},
           "at_bound": [int(nodes[k]) for k in range(nn) if tn[k] >= 59.9 or tn[k] <= 2.01]}
    return click, noise, rep


# ---------------------------------------------------------------- CLI

def build(out_dir, name="sabgm_t0.wav"):
    seg, i_on, t_on = reference(name)
    sub, sub_rep = fit_sub(seg, i_on)
    modes = fit_body(seg, i_on)
    body = {"layer": "body", "end_ms": 100.0, "end_fade_ms": 6.0, "modes": modes}
    hf = harmonic_fit([m["f"] for m in modes if m["f"] >= 500])
    sub_p = {"layer": "sub", **{k: round(v, 3) for k, v in sub.items()}}
    sig_body = L.render_body(body, len(seg) + 0, SR)   # clock starts at 0: shift so t=0 is the onset
    tshift = np.zeros(len(seg))
    full = np.zeros(len(seg) + i_on)
    b = L.render_body(body, len(seg), SR)
    sig_body = np.zeros(len(seg))
    sig_body[i_on:] = b[:len(seg) - i_on]
    click, noise, cn_rep = fit_click_noise(seg, i_on, sig_body)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for nm, p in (("click", click), ("noise", noise), ("body", body), ("sub", sub_p)):
        (out / f"{nm}.json").write_text(json.dumps(p, indent=1) + "\n")
    rep = {"source": name, "click_onset_s": t_on, "sub": sub_rep, "body_harmonic_fit_500up": {"f0": hf[0], "k": hf[1], "err_pct": hf[2]},
           "click_noise": cn_rep, "n_modes": len(modes)}
    (out / "fit-report.json").write_text(json.dumps(rep, indent=1) + "\n")
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(L.PARAMS))
    a = ap.parse_args(argv)
    print(json.dumps(build(a.out), indent=1))


if __name__ == "__main__":
    main()
