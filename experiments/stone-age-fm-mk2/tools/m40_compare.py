"""M40: 20 s A/B/C/D comparison of the t0 window, plus per-layer solo / in-mix / muted files.

    python -m tools.m40_compare [--out scratch/m40/out]

A = original (loudness matched to B), B = Mix7 as is, C = B with only Air replaced by an FM render,
D = B with only Dry replaced by an FM render. Everything else (Hands, Low, notes, velocities, timing,
per-channel level, mix gain) is the Mix7 stems untouched. FM render only (emu), never source samples.
Needs the Samgir bundle at scratch/samgir-agent and scratch/axes/dryfit2.jsonl (both gitignored).
Audio is never committed.
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from axes.stereo import stereo_space
from candidates import build as b
from candidates import search as s

SAMGIR = b.MK2 / "scratch" / "samgir-agent"
LAYERS = ("Air", "Dry", "Hands", "Low")
SLOT = 5.0


def read_stem(name):
    sr, x = wavfile.read(SAMGIR / "V7" / f"{name}.wav")
    assert sr == b.SR
    return x[:b.N].astype(np.float64) / 32768.0  # (n, 2)


def original_window(tmp):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(SAMGIR / "upload" / "sabgm_t0.ogg"),
                    "-ar", str(b.SR), str(tmp)], check=True)
    sr, x = wavfile.read(tmp)
    return x[b.START:b.START + b.N].astype(np.float64) / 32768.0


def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x) ** 2)))


def match_channels(layer_lr, ref_lr):
    """(2, n) layer scaled so each channel has the RMS of the stem it replaces (level and pan fixed)."""
    return np.stack([layer_lr[c] * rms(ref_lr[:, c]) / (rms(layer_lr[c]) + 1e-12) for c in range(2)], 1)


def dryfit_params():
    rows = [json.loads(l) for l in open(b.MK2 / "scratch" / "axes" / "dryfit2.jsonl")]
    best = min(rows, key=lambda r: r["train"])
    return {**s.base_params(), **best["params"]}, best


def new_air(r, old):
    """c11 FM voice on the V7 Air notes, dry first, then the r4-08 hall (rt60 2.5 s, wet 0.9, width 0.5)."""
    p = s.base_params()
    dry = r.layer(p, r.air)
    heard = stereo_space(dry, 2.5, 0.9, 0.5, 0.0)
    return match_channels(heard, old), dry, p


def new_dry(r, old):
    """M30 dry-voice fit (dryfit2 best train) on the V7 Dry notes, dry, per-channel level of the old Dry stem."""
    p, best = dryfit_params()
    notes = b.midi_notes(b.midi_tracks(SAMGIR / "V7" / "Mix7.mid")[2])
    mono = r.layer(p, notes)
    return match_channels(np.stack([mono, mono]), old), mono, p, best


def write(path, x, sr_out=44100, fade=0.005):
    x = np.asarray(x, float)
    x = resample_poly(x, sr_out // b.SR, 1, axis=0)
    k = int(fade * sr_out)
    ramp = np.linspace(0, 1, k)[:, None]
    x[:k] *= ramp
    x[-k:] *= ramp[::-1]
    peak = np.abs(x).max()
    assert peak < 1.0, (path, peak)
    wavfile.write(path, sr_out, np.round(x * 32767).astype(np.int16))
    return peak


def slot(x, sr_out=44100):
    n = int(SLOT * b.SR)
    return np.pad(x, ((0, n - len(x)), (0, 0)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=b.MK2 / "scratch" / "m40" / "out")
    a = ap.parse_args()
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    stems = {n: read_stem(n) for n in LAYERS}
    mix_b = sum(stems.values())
    orig = original_window(out.parent / "_orig22k.wav")
    r = s.Renderer(SAMGIR)
    air_new, air_dry, air_p = new_air(r, stems["Air"])
    dry_new, dry_mono, dry_p, dry_best = new_dry(r, stems["Dry"])
    mix_c = mix_b - stems["Air"] + air_new
    mix_d = mix_b - stems["Dry"] + dry_new
    g_a = rms(mix_b) / rms(orig)
    mix_a = orig * g_a
    peaks = {"A": np.abs(mix_a).max(), "B": np.abs(mix_b).max(), "C": np.abs(mix_c).max(), "D": np.abs(mix_d).max()}
    common = min(1.0, 0.98 / max(peaks.values()))
    files = {
        "A_original": mix_a, "B_mix7": mix_b, "C_air_replaced": mix_c, "D_dry_replaced": mix_d,
        "air_solo_mix7": stems["Air"], "air_solo_fm": air_new, "air_solo_fm_dryonly": np.stack([air_dry, air_dry], 1),
        "dry_solo_mix7": stems["Dry"], "dry_solo_fm": dry_new,
        "air_muted_in_mix": mix_b - stems["Air"], "dry_muted_in_mix": mix_b - stems["Dry"],
    }
    # solo files: common listening level of the replaced pair so that old vs new are comparable (same gain)
    for n, x in files.items():
        write(out / f"{n}.wav", x * common)
    four = np.concatenate([slot(files[k] * common) for k in ("A_original", "B_mix7", "C_air_replaced", "D_dry_replaced")])
    write(out / "ABCD_20s.wav", four)
    info = dict(window_start=b.START, window_samples=b.N, sr_out=44100, common_gain=common, gain_A_to_B_rms=g_a,
                peaks=peaks, rms={k: [rms(v[:, 0]), rms(v[:, 1])] for k, v in files.items() if v.ndim == 2 and v.shape[1] == 2},
                air_params=air_p, dry_params=dry_p, dry_fit_train=dry_best["train"], dry_fit_valid=dry_best["valid"])
    (out / "info.json").write_text(json.dumps(info, indent=1, default=float))
    print(json.dumps({k: info[k] for k in ("common_gain", "gain_A_to_B_rms", "peaks", "dry_fit_train")}, default=float))


if __name__ == "__main__":
    main()
