"""Per-note timbre table over all cached stems (no analysis, only numbers).

Usage (from experiments/stone-age-fm-mk2/): uv run python tools/timbre_stats.py [--stems other,bass]
Background: nohup uv run python tools/timbre_stats.py > scratch/timbre.log 2>&1 &   (resumable)

For every cleaned note (tools/cleanup_notes.py defaults) of every (ogg, stem): spectral centroid
over 100 ms after the onset, attack time (to 90% of the peak envelope), decay time (peak to -6 dB,
capped at the note length) and harmonic ratios h2..h5 relative to the fundamental (dB).
One csv per (ogg, stem) in scratch/timbre/parts/ (existing parts are skipped), merged into
scratch/timbre/timbre_stats.csv at the end. Times in seconds from the start of the ogg.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cleanup_notes as cn  # noqa: E402
import crosscheck as cc  # noqa: E402

OUT = cc.HERE / "scratch" / "timbre"
COLS = ["ogg", "stem", "start_s", "dur_s", "midi", "vel", "centroid_hz", "attack_s", "decay_s",
        "h2_db", "h3_db", "h4_db", "h5_db"]
HOP = 0.005


def note_row(x, sr, n):
    i0 = int(n["start_s"] * sr)
    seg = x[i0:i0 + int(max(0.1, min(n["dur_s"], 1.5)) * sr)]
    if len(seg) < int(0.03 * sr):
        return None
    h = int(HOP * sr)
    env = np.array([np.sqrt(np.mean(seg[i:i + h] ** 2)) for i in range(0, len(seg) - h + 1, h)])
    if not len(env) or env.max() <= 1e-9:
        return None
    pk = int(env.argmax())
    attack = float(np.argmax(env >= 0.9 * env.max()) * HOP)
    below = np.nonzero(env[pk:] <= env.max() / 2)[0]
    decay = float((below[0] if len(below) else len(env) - pk) * HOP)
    win = x[i0 + pk * h: i0 + pk * h + int(0.1 * sr)]
    win = win if len(win) >= 256 else seg
    spec = np.abs(np.fft.rfft(win * np.hanning(len(win)), n=max(8192, len(win))))
    f = np.fft.rfftfreq(max(8192, len(win)), 1 / sr)
    centroid = float((f * spec).sum() / (spec.sum() + 1e-12))
    f0 = 440 * 2 ** ((n["midi"] - 69) / 12)

    def amp(k):
        m = (f >= k * f0 * 0.97) & (f <= k * f0 * 1.03)
        return float(spec[m].max()) if m.any() else 1e-12
    base = amp(1) + 1e-12
    hs = [20 * np.log10((amp(k) + 1e-12) / base) for k in (2, 3, 4, 5)]
    return [n["start_s"], n["dur_s"], n["midi"], n["vel"], round(centroid, 1), round(attack, 3), round(decay, 3)] + [round(v, 1) for v in hs]


def stem_part(name, folder, stem, out=OUT, clean=cn.clean_stem):
    path = out / "parts" / f"{name}-{stem}.csv"
    if path.exists():
        return path, True
    notes = clean(name, folder, stem, cn.Params())[0]
    sr, x = cc.read_wav_mono(folder / "stems" / f"{stem}.wav")
    rows = [[name, stem] + r for r in (note_row(x, sr, n) for n in notes) if r]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    with tmp.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        w.writerows(rows)
    tmp.rename(path)
    return path, False


def merge(out=OUT):
    with (out / "timbre_stats.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for p in sorted((out / "parts").glob("*.csv")):
            w.writerows(list(csv.reader(p.open()))[1:])


def run_all(index, stems, stems_dir=cn.STEMS, out=OUT, clock=time.monotonic, log=print, **kw):
    for name in sorted(index):
        for stem in stems:
            t = clock()
            path, cached = stem_part(name, stems_dir / index[name], stem, out, **kw)
            log(f"[{name}/{stem}] {'cached' if cached else f'{clock() - t:.1f}s'}")
    merge(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stems", default="other,bass")
    a = ap.parse_args()
    run_all(json.loads((cn.STEMS / "index.json").read_text()), a.stems.split(","))
    print("done", OUT / "timbre_stats.csv")


if __name__ == "__main__":
    main()
