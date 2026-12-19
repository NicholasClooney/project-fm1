"""Build blind test 1 (original vs G vs latest, pre-flute opening) under scratch/m23-1-out/blind-1/.

    scratch/marinas-lab/venv/bin/python tools/m23_1/blind/make_test1.py [--out DIR]

Run from a worktree under scratch/ or from the repo root (inputs are found in the main checkout).
Steps: cut every file at the flute entry, time-align G and latest to the original (onset-envelope
cross-correlation, whole-sample shift), put all three at one K-weighted loudness, write the manifest.
Candidates: G (marinas-G.wav, one tanh soft clip over the mix) and latest through the same single soft
clip (audit stage_g: same stems as the shipped latest, summed raw, one tanh, not the shipped
separately-clipped mix). A third candidate is the shipped latest as the user heard it (decoded m4a, its
own separately clipped chain). Audio stays git-ignored.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loudness  # noqa: E402

FLUTE_ENTRY = 9.73   # first flute note in the Marinas score (tools/m23_1/audit, marinas_score)
CUT = 9.70           # cut here, 30 ms before the flute
FADE = 0.010
PEAK = 0.95


def find_root():
    for d in (Path.cwd(), *Path.cwd().parents):
        if (d / "scratch/marinas-lab/f-baseline").exists():
            return d
    raise SystemExit("main checkout with scratch/marinas-lab not found")


def mono(path):
    x, rate = loudness.read_wav(path)
    return x.mean(axis=1), rate


def onset_env(x, rate):
    x = sosfilt(butter(4, 300 / (rate / 2), "high", output="sos"), x)
    h = int(0.002 * rate)
    e = np.sqrt(np.convolve(x * x, np.ones(h) / h, "same"))
    return np.maximum(np.diff(e, prepend=0), 0)


def lag_samples(ref, x, rate, n, max_ms=100):
    """Samples by which x is late relative to ref over the first n samples (negative: early)."""
    a, b = onset_env(ref, rate)[:n], onset_env(x, rate)[: n + 8000]
    m = int(max_ms / 1000 * rate)
    scores = [np.dot(a[: n - k], b[k:n]) if k >= 0 else np.dot(a[-k:n], b[: n + k]) for k in range(-m, m + 1)]
    return int(np.argmax(scores)) - m


def shift_early(x, k):
    """Move x earlier by k samples (k >= 0), padding the end with zeros."""
    return np.concatenate([x[k:], np.zeros(k)]) if k >= 0 else np.concatenate([np.zeros(-k), x[:k]])


def write16(path, x, rate, scale):
    wavfile.write(path, rate, np.round(np.clip(x * scale, -1, 1) * 32767).astype(np.int16))


def main():
    root = find_root()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(root / "scratch/m23-1-out/blind-1"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    lab, aud = root / "scratch/marinas-lab", root / "scratch/m23-1-out/audit"
    ref, rate = mono(lab / "f-baseline/reference/clip.wav")
    srcs = {"g": lab / "baseline-G/marinas-G.wav", "latest-joint": aud / "mixchain-latest-joint.wav",
            "latest-as-heard": aud / "ref/marinas-latest-20s-decoded.wav"}
    n = int(CUT * rate)
    report = {"flute_entry_s": FLUTE_ENTRY, "cut_s": CUT, "fade_s": FADE, "rate": rate, "lag_samples": {}}
    sig = {"original": ref[:n].copy()}
    for name, p in srcs.items():
        x, r = mono(p)
        assert r == rate
        k = lag_samples(ref, x, rate, n)
        report["lag_samples"][name] = k
        sig[name] = shift_early(x, k)[:n]
    fade = np.ones(n)
    nf = int(FADE * rate)
    fade[-nf:] = np.linspace(1, 0, nf)
    sig = {k: v * fade for k, v in sig.items()}
    lufs0 = {k: loudness.lufs(v[:, None], rate) for k, v in sig.items()}
    target = lufs0["original"]
    gains = {k: 10 ** ((target - lufs0[k]) / 20) for k in sig}
    peak = max(np.abs(sig[k]).max() * gains[k] for k in sig)
    common = min(1.0, PEAK / peak)       # one common scale keeps equal loudness
    report["lufs_before"] = lufs0
    report["gain_to_match_db"] = {k: 20 * np.log10(g) for k, g in gains.items()}
    report["common_scale_db"] = 20 * np.log10(common)
    for k, v in sig.items():
        write16(out / f"{k}.wav", v * gains[k], rate, common)
    after = {k: loudness.lufs(loudness.read_wav(out / f"{k}.wav")[0], rate) for k in sig}
    report["lufs_after"] = after
    report["crest_db"] = {k: 20 * np.log10(np.abs(v).max() / np.sqrt(np.mean(v * v))) for k, v in sig.items()}
    manifest = {"reference": {"file": "original.wav"},
                "candidates": [{"id": "g", "file": "g.wav"}, {"id": "latest-joint", "file": "latest-joint.wav"},
                               {"id": "latest-as-heard", "file": "latest-as-heard.wav"}],
                "loop": {"start": 0.0, "end": CUT},
                "loops": [{"start": 0.0, "end": CUT}, {"start": 0.0, "end": 4.0}, {"start": 4.0, "end": 8.0}]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out / "build-report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
