"""Build the degradation dataset: render each spec, compute its features against the reference,
append one JSON line per clip to scratch/degrade/features.jsonl (resumes by id).

    uv run python -m degrade.dataset build [--seeds 100] [--workers 4] [--keep-audio 1]
"""
import argparse
import json
import os
import wave
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from . import features, spec as sp
from .ops import SR

MK2 = Path(__file__).resolve().parent.parent
OUT = MK2 / "scratch" / "degrade"
SCRATCH_ROOT = MK2.parents[2]  # repo scratch/ when run in a worktree, repo root otherwise
WINDOW_START = 647868 * 2  # the t0 window (22050 Hz sample 647868) at 44100 Hz
WINDOW_N = 107979 * 2
T0_TRACK = SCRATCH_ROOT / "stoneage" / "sabgm_t0.wav"  # whole track, 44100 Hz stereo
# The inputs sit in sibling worktrees; override with the flags of `build` or these environment variables.
SYNTHETIC = Path(os.environ.get("MK2_SYNTHETIC_ANCHOR", SCRATCH_ROOT / "m28-1-g" / "experiments" / "stone-age-fm-mk2" / "scratch" / "synthetic-anchor" / "synthetic-anchor.wav"))
NOTES = Path(os.environ.get("MK2_T0_NOTES", SCRATCH_ROOT / "m28-1-c" / "experiments" / "stone-age-fm-mk2" / "scratch" / "cleaned" / "sabgm_t0" / "other-5de09ce40dd2.json"))
SOURCES = {
    "original": T0_TRACK,  # read as a window, see _load
    "synthetic": SYNTHETIC,
}


def read_wav(path):
    """(n, 2) float at SR (44100). Mono files are duplicated to both channels."""
    with wave.open(str(path)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        assert w.getsampwidth() == 2, path
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float).reshape(-1, ch) / 32768.0
    if ch == 1:
        x = np.repeat(x, 2, axis=1)
    if sr != SR:
        g = np.gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g, axis=0)
    return x


def read_window(path, start=WINDOW_START, n=WINDOW_N):
    """The t0 window of the full-length native track (44100 Hz stereo)."""
    with wave.open(str(path)) as w:
        assert w.getframerate() == SR and w.getnchannels() == 2, path
        w.setpos(start)
        return np.frombuffer(w.readframes(n), dtype="<i2").astype(float).reshape(-1, 2) / 32768.0


def write_wav(path, x):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    x = np.asarray(x)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def is_mono(x):
    """True when the side channel is silent (a mono source copied to both channels)."""
    return float(np.mean((x[:, 0] - x[:, 1]) ** 2)) < 1e-10 * (float(np.mean(x ** 2)) + 1e-30) + 1e-14


def read_notes(path):
    return json.loads(Path(path).read_text())["notes"]


_ctx = {}


def _load(key, path):
    return read_window(path) if key == "original" else read_wav(path)[:WINDOW_N]


def _init(sources, notes, audio_dir):
    _ctx["x"] = {k: _load(k, p) for k, p in sources.items()}
    _ctx["ref"] = {k: features.Reference(v) for k, v in _ctx["x"].items()}
    _ctx["notes"] = notes
    _ctx["audio"] = audio_dir


def work(item):
    s, keep = item
    y = sp.render(s, _ctx["x"][s.source], _ctx["notes"])
    if keep and _ctx["audio"]:
        write_wav(Path(_ctx["audio"]) / f"{s.id}.wav", y)
    row = {"id": s.id, "source": s.source, "axis": s.axis, "variant": s.variant, "level_idx": s.level_idx,
           "level": s.level, "seed": s.seed, "severity": s.severity}
    row["f"] = features.compute(_ctx["ref"][s.source], y)
    return row


def done_ids(path):
    out = set()
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            try:
                out.add(json.loads(line)["id"])
            except (ValueError, KeyError):
                pass  # a half line from a killed run
    return out


def build(sources, notes, seeds, out_dir, workers=4, keep_audio_seeds=1, log=print, pool_factory=Pool):
    """Render and score every missing spec. Returns the number of new rows."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "features.jsonl"
    have = done_ids(path)
    mono = [k for k, p in sources.items() if is_mono(_load(k, p))]
    if mono:
        log(f"mono sources (no width clips): {mono}")
    todo = [(s, s.seed < keep_audio_seeds) for s in sp.grid(list(sources), range(seeds), mono) if s.id not in have]
    log(f"{len(have)} cached, {len(todo)} to render")
    if not todo:
        return 0
    with open(path, "a") as fh, pool_factory(workers, initializer=_init, initargs=(sources, notes, str(out_dir / "audio"))) as pool:
        for i, row in enumerate(pool.imap_unordered(work, todo, chunksize=8), 1):
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            if i % 500 == 0:
                log(f"{i}/{len(todo)}")
    return len(todo)


def load_rows(path):
    rows = {}
    for line in Path(path).read_text().splitlines():
        try:
            r = json.loads(line)
            rows[r["id"]] = r
        except (ValueError, KeyError):
            pass
    return list(rows.values())


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--seeds", type=int, default=100)
    b.add_argument("--workers", type=int, default=4)
    b.add_argument("--keep-audio", type=int, default=1, help="write wavs for seeds below this")
    b.add_argument("--out", default=str(OUT))
    b.add_argument("--synthetic", default=str(SYNTHETIC), help="synthetic-anchor.wav (mono 22,050 Hz)")
    b.add_argument("--notes", default=str(NOTES), help="cleaned `other` notes json of t0")
    a = p.parse_args(argv)
    build({**SOURCES, "synthetic": Path(a.synthetic)}, read_notes(a.notes), a.seeds, a.out, a.workers, a.keep_audio)


if __name__ == "__main__":
    main()
