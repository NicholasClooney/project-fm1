"""Build blind test 2 (original first hit vs G first hit vs 3 synth renders) under scratch/m23-1-out/blind-2/.

    scratch/marinas-lab/venv/bin/python tools/m23_1/blind/make_test2.py [--out DIR]

D's synth renders are single first hits (0.13 s) at 22.05 kHz plus 0.5 s of silence for looping, while G is a
9.7 s opening at 44.1 kHz. So the anchor is G's own first hit: G is aligned to the original by onset-envelope
lag (as in test 1), then the same 0 to 0.13 s window is cut from the original (the reference) and from G.
Both are resampled to 22.05 kHz (so sample rate is no cue), get a 10 ms fade at the cut and the same 0.5 s
silent tail, then all five files are put at the original hit's K-weighted loudness with one common scale.
Candidate choice is by measured quality and diversity only (metrics.json / table.md), never by listening;
the reasons go into build-report.json. Slot to id mapping is only in the results file the server writes.
"""
import argparse
import json
import sys
from math import gcd
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loudness  # noqa: E402
from make_test1 import find_root, lag_samples, shift_early, write16  # noqa: E402

HIT = 0.13        # D's extracted first hit: 0 to 0.13 s of the clip
TAIL = 0.5        # silence after the hit, for looping
FADE = 0.010
PEAK = 0.95
RATE = 22050
ALIGN_FROM, ALIGN_S = 1.0, 1.4   # clip window (s) for the onset-envelope lag of G against the original
MATCH_NCC = 0.85                  # first clip position where the hit template matches at least this well

# (synth id, reason). Chosen from table.md / metrics.json, not by ear.
PICKS = [
    ("d-16", "hybrid / balanced: lowest spectral error of all 20 at every FFT size (stft 4.1/4.1/4.5 dB), "
             "sub pitch 63 vs 63 Hz, best of the 'balanced' trade-off versions"),
    ("d-06", "additive / thump: best waveform match above 300 Hz (xcorr 0.68, highest of 20) and lowest-class fit "
             "loss (7.9), a different model and version from the first pick"),
    ("d-17", "noise_res / airy: best of the noise-plus-resonator and airy versions (stft 4.7/5.3/5.9 dB, centroid "
             "0.13 oct), adds a third model family and the third version that still tracks the reference"),
]
NOT_PICKED = ("fm renders: worst xcorr (0.12 to 0.23) and stft 4.9 to 8.1 dB; modal: stft 4.9 to 8.2 dB; "
              "punch versions: fit loss 13 to 24; noise_res-thump (d-02) and hybrid-thump (d-07) measure as well as "
              "the picks but repeat a model or version already in the set")


def to_hit(x, rate_in, n_in):
    x = x[:n_in].copy()
    nf = int(FADE * rate_in)
    x[-nf:] *= np.linspace(1, 0, nf)
    g = gcd(RATE, rate_in)
    return resample_poly(x, RATE // g, rate_in // g)


def main():
    root = find_root()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(root / "scratch/m23-1-out/blind-2"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    lab, synth = root / "scratch/marinas-lab", root / "scratch/m23-1-out/synth"
    ref, rate = loudness.read_wav(lab / "f-baseline/reference/clip.wav")
    ref = ref.mean(axis=1)
    g, r2 = loudness.read_wav(lab / "baseline-G/marinas-G.wav")
    g = g.mean(axis=1)
    assert r2 == rate
    a = int(ALIGN_FROM * rate)
    lag = lag_samples(ref[a:], g[a:], rate, int(ALIGN_S * rate))
    g = shift_early(g, lag)
    # The reference is D's extracted first hit of the track (what the synths were fitted to). The recording
    # clip starts 0.089 s into the track, so it holds a replay of that hit, not the first one: find the first
    # clip position where the same percussive sound (above 300 Hz) matches and cut G there.
    tmpl, _ = loudness.read_wav(synth / "audio/reference_extracted.wav")
    n_in = int(HIT * rate)
    n_t = int(HIT * RATE)
    hp = butter(4, 300 / (RATE / 2), "high", output="sos")
    t = sosfilt(hp, tmpl.mean(axis=1)[:n_t])
    c = sosfilt(hp, resample_poly(ref[: 10 * rate], 1, 2))
    ncc = fftconvolve(c, t[::-1], "valid") / (np.sqrt(np.maximum(fftconvolve(c * c, np.ones(n_t), "valid"), 1e-9)) * np.linalg.norm(t))
    peaks = [i for i in range(1, len(ncc) - 1) if ncc[i] > MATCH_NCC and ncc[i] >= ncc[i - 1] and ncc[i] >= ncc[i + 1]]
    start = peaks[0] * 2   # sample index in the 44.1 kHz clip
    tail = np.zeros(int(TAIL * RATE))
    sig = {"original": tmpl.mean(axis=1)[:n_t] * np.linspace(1, 1, n_t),
           "g": np.concatenate([to_hit(g[start:], rate, n_in), tail])}
    sig["original"] = np.concatenate([to_hit(np.repeat(sig["original"], 2), rate, n_in), tail])
    ids = {}
    for sid, _ in PICKS:
        x, r = loudness.read_wav(synth / f"audio/{sid}.wav")
        assert r == RATE
        x = x.mean(axis=1)[:n_t]
        x[-int(FADE * RATE):] *= np.linspace(1, 0, int(FADE * RATE))   # same 10 ms fade as the cut hits
        sig[sid] = np.concatenate([x, tail])
    n = max(len(v) for v in sig.values())
    sig = {k: np.pad(v, (0, n - len(v))) for k, v in sig.items()}
    lufs0 = {k: loudness.lufs(v[:, None], RATE) for k, v in sig.items()}
    target = lufs0["original"]
    gains = {k: 10 ** ((target - lufs0[k]) / 20) for k in sig}
    peak = max(np.abs(sig[k]).max() * gains[k] for k in sig)
    common = min(1.0, PEAK / peak)
    for k, v in sig.items():
        write16(out / f"{k}.wav", v * gains[k], RATE, common)
    after = {k: loudness.lufs(loudness.read_wav(out / f"{k}.wav")[0], RATE) for k in sig}
    ref_hit = sig["original"][: int(HIT * RATE)]
    corr = {k: float(np.corrcoef(ref_hit, sig[k][: len(ref_hit)])[0, 1]) for k in sig}
    report = {"hit_s": HIT, "tail_s": TAIL, "rate": RATE, "g_lag_samples_at_44100": lag,
              "g_lag_window_s": [ALIGN_FROM, ALIGN_FROM + ALIGN_S], "clip_hit_start_s": start / rate, "clip_hit_ncc": float(ncc[peaks[0]]), "lufs_before": lufs0, "lufs_after": after,
              "gain_to_match_db": {k: 20 * np.log10(g_) for k, g_ in gains.items()},
              "common_scale_db": 20 * np.log10(common),
              "peak_after": {k: float(np.abs(sig[k]).max() * gains[k] * common) for k in sig},
              "waveform_corr_with_original_hit": corr,
              "picks": [{"id": s, "reason": why} for s, why in PICKS], "not_picked": NOT_PICKED,
              "anchor": "G hit: marinas-G.wav aligned to the clip, cut at the first clip position where the first-hit percussive sound matches (0.13 s window)"}
    cands = [{"id": "g", "file": "g.wav"}] + [{"id": s, "file": f"{s}.wav"} for s, _ in PICKS]
    total = HIT + TAIL
    manifest = {"reference": {"file": "original.wav"}, "candidates": cands,
                "loop": {"start": 0.0, "end": total},
                "loops": [{"start": 0.0, "end": total}, {"start": 0.0, "end": 0.3}]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out / "build-report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
