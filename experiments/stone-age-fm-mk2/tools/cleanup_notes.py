"""Scripted clean-up of the raw basic-pitch notes of every stem. No hand edits.

Usage (from experiments/stone-age-fm-mk2/): uv run python tools/cleanup_notes.py [--min-vel N] [--stems other,bass]

Three steps per stem, in this order (see docs/technical/note-cleanup.md):
  1. snap: move each note onset to the nearest detected stem onset (spectral flux of the stem wav)
     inside [-snap_back, +snap_fwd] s; basic-pitch onsets lag 50 to 85 ms. A note with no onset in
     range is shifted by the median lag of the snapped notes. The note end stays where it was.
  2. harmonics: drop a note that sits 12 or 19 semitones above a note with at least its velocity
     and the same onset (within harmonic_tol s).
  3. threshold: drop notes below min_vel (basic-pitch velocity = model confidence, 1 to 127).
Every stem's result is cached in scratch/cleaned/<name>/<stem>-<key>.json, where key hashes the
parameters and the bytes of the raw midi and stem wav; a rerun with the same inputs does nothing.
Times are seconds from the start of the ogg. Reads scratch/stems/index.json (tools/transcribe_all.py).
"""
import argparse
import hashlib
import json
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crosscheck  # noqa: E402
import midi_io  # noqa: E402

VERSION = 1  # bump when a step's behaviour changes, so old cache entries are not reused
HERE = crosscheck.HERE
STEMS = HERE / "scratch" / "stems"
OUT = HERE / "scratch" / "cleaned"


@dataclass(frozen=True)
class Params:
    snap_back: float = 0.15       # look this far before the transcribed onset for a detected onset
    snap_fwd: float = 0.03        # and this far after it
    onset_k: float = 3.0          # onset detector threshold, in robust sigmas of the flux
    onset_gap: float = 0.05       # minimum gap between detected onsets
    harmonic_steps: tuple = (12, 19)
    harmonic_tol: float = 0.06    # "same onset", after snapping
    min_vel: int = 40             # confidence threshold; 0 keeps everything


# ---- steps (pure functions on [{start_s, dur_s, midi, vel}]) ----------------
def snap(notes, onsets, p):
    """Move onsets to detected stem onsets. Returns (notes, median lag in s of the snapped notes)."""
    onsets = np.asarray(sorted(onsets))
    lags, snapped = [], []
    for n in notes:
        t = n["start_s"]
        near = onsets[(onsets >= t - p.snap_back) & (onsets <= t + p.snap_fwd)] if len(onsets) else []
        if len(near):
            snapped.append((n, float(near[np.argmin(np.abs(near - t))])))
            lags.append(t - snapped[-1][1])
        else:
            snapped.append((n, None))
    shift = float(np.median(lags)) if lags else 0.0
    out = []
    for n, o in snapped:
        start = o if o is not None else max(0.0, n["start_s"] - shift)
        end = n["start_s"] + n["dur_s"]
        out.append(dict(n, start_s=start, dur_s=max(0.03, end - start)))
    return sorted(out, key=lambda n: (n["start_s"], n["midi"])), shift


def drop_harmonics(notes, p):
    keep = []
    for n in notes:
        dup = any(m is not n and m["midi"] == n["midi"] - s and m["vel"] >= n["vel"]
                  and abs(m["start_s"] - n["start_s"]) <= p.harmonic_tol
                  for m in notes for s in p.harmonic_steps)
        if not dup:
            keep.append(n)
    return keep


def threshold(notes, p):
    return [n for n in notes if n["vel"] >= p.min_vel]


def clean(notes, onsets, p):
    """Snap, drop harmonic duplicates, threshold. Returns (notes, report dict)."""
    snapped, shift = snap(notes, onsets, p)
    harm = drop_harmonics(snapped, p)
    final = threshold(harm, p)
    return final, dict(raw=len(notes), after_harmonics=len(harm), kept=len(final), median_lag_s=round(shift, 4))


# ---- inputs ------------------------------------------------------------------
def stem_onsets(wav, p):
    sr, x = crosscheck.read_wav_mono(wav)
    return crosscheck.drum_onsets(x, sr, min_gap=p.onset_gap, k=p.onset_k)


def raw_notes(folder, stem):
    return crosscheck.load_stem_notes(folder, stem)


def digest(*parts):
    h = hashlib.sha256()
    for part in parts:
        h.update(part if isinstance(part, bytes) else str(part).encode())
    return h.hexdigest()[:12]


def cache_key(folder, stem, p):
    midi = (folder / "midi" / f"{stem}.mid").read_bytes()
    wav = (folder / "stems" / f"{stem}.wav").read_bytes()
    return digest(f"v{VERSION}", json.dumps(asdict(p), sort_keys=True), midi, wav)


def clean_stem(name, folder, stem, p, out=OUT, load=raw_notes, detect=stem_onsets):
    """Cached clean-up of one stem. Returns (notes, report, was_cached)."""
    path = out / name / f"{stem}-{cache_key(folder, stem, p)}.json"
    if path.exists():
        d = json.loads(path.read_text())
        return d["notes"], d["report"], True
    notes, report = clean(load(folder, stem), detect(folder / "stems" / f"{stem}.wav", p), p)
    crosscheck.dump(path, notes)  # writes the list; rewrite with the report next to it
    path.write_text(json.dumps(dict(params=asdict(p), report=report, notes=json.loads(path.read_text())), indent=1) + "\n")
    return notes, report, False


def run_all(index, stems, p, stems_dir=STEMS, out=OUT, clock=time.monotonic, log=print, **kw):
    """Clean every (ogg, stem). Returns {name: {stem: report}}."""
    res = {}
    for name in sorted(index):
        for stem in stems:
            t = clock()
            _, rep, cached = clean_stem(name, stems_dir / index[name], stem, p, out, **kw)
            res.setdefault(name, {})[stem] = rep
            log(f"[{name}/{stem}] {rep['raw']} -> {rep['kept']} notes (lag {rep['median_lag_s'] * 1000:.0f} ms)"
                f"{' cached' if cached else f' {clock() - t:.1f}s'}")
    return res


def load_cleaned(name, stem, p, stems_dir=STEMS, out=OUT, index=None):
    """The cleaned notes of one stem (computing them if needed), seconds from the start of the ogg."""
    index = index or json.loads((stems_dir / "index.json").read_text())
    return clean_stem(name, stems_dir / index[name], stem, p, out)[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    d = Params()
    ap.add_argument("--stems", default="other,bass", help="comma list of stems to clean")
    ap.add_argument("--min-vel", type=int, default=d.min_vel)
    ap.add_argument("--onset-k", type=float, default=d.onset_k)
    ap.add_argument("--stems-dir", type=Path, default=STEMS)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    p = Params(min_vel=a.min_vel, onset_k=a.onset_k)
    index = json.loads((a.stems_dir / "index.json").read_text())
    run_all(index, a.stems.split(","), p, a.stems_dir, a.out)


if __name__ == "__main__":
    main()
