"""Stage 1: fit the dry voice to partial tracks of single-note targets, then hand the best voices to the axes search.

    nohup uv run python -m axes.dryfit --targets TARGETS_DIR --workers 8 > scratch/axes/dryfit.out 2>&1 &

Pitches of the given grade are split into train (every other one) and validation (the rest); the search uses the
train pitches only and every cached point also stores the validation distance, so fit and held-out error sit side
by side. Seeds: c11, every .vced voice of the repo (and scratch/axes/seed_voices), top points of earlier searches,
random points. Cached in scratch/axes/dryfit.jsonl (resumable). Same (mu+lambda) strategy and plateau stopper as
axes.search. The result is a ranking of voices by dry partial-track match, not a quality score.
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from candidates import build as b
from candidates import search as s
from candidates.search_other_reverb import Plateau

from . import params as pm
from . import partials as pt
from . import search as ax
from . import targets as tg

OUT = ax.OUT
VOICE_KEYS = [k for k in s.SPACE if k not in ("oct_gain", "layer_gain")]
SEEDS_TOP = 20


def split(pitches):
    ps = sorted(pitches)
    return ps[0::2], ps[1::2]


def load_targets(folder, grades=("good",)):
    out = {}
    for p in tg.pitches(folder, grades):
        sr, x = wavfile.read(Path(folder) / f"note{p}.wav")
        x = x.astype(np.float64)
        out[p] = pt.tracks(x.mean(1) if x.ndim == 2 else x, p, tg.ONSET_S)
    return out


def note_tracks(voice, pitch, emu_render=b.emu_render):
    return pt.tracks(tg.render_note(voice, pitch, emu_render), pitch, tg.ONSET_S)


def mean_distance(voice, targets, pitches, emu_render=b.emu_render):
    d = [pt.distance(targets[p], note_tracks(voice, p, emu_render)) for p in pitches]
    d = [x for x in d if not np.isnan(x)]
    return float(np.mean(d)) if d else float("nan")


def full(p):
    return {**s.base_params(), **p}


def clip(p):
    q = s.clip(full(p))
    return {k: q[k] for k in VOICE_KEYS}


_state = {}


def evaluate(args):
    folder, grades, p = args
    if "t" not in _state:
        _state["t"] = load_targets(folder, grades)
    t = _state["t"]
    tr, va = split(t)
    return dict(key=s.key(p), params=p, train=mean_distance(full(p), t, tr), valid=mean_distance(full(p), t, va))


def seed_points(cache_dir):
    pts = [clip(s.base_params())]
    for d in (b.VOICES, OUT / "seed_voices"):
        for f in sorted(Path(d).glob("*.vced")):
            if f.stat().st_size >= 136:
                pts.append(clip(pm.from_vced(f.read_bytes())))
    for name in ax.SEED_CACHES:
        path = Path(cache_dir) / name
        if path.exists():
            rows = sorted(s.load_cache(path).values(), key=lambda r: r["loss"])[:SEEDS_TOP]
            pts += [clip(r["params"]) for r in rows]
    return pts


def rank_bank(vced_dir, targets):
    """Exact (unmapped) voices of a folder of .vced files ranked by dry partial-track distance: [(train, valid, name)]."""
    tr, va = split(targets)
    rows = []
    for f in sorted(Path(vced_dir).glob("*.vced")):
        v = f.read_bytes()
        if len(v) >= 155:
            rows.append((mean_distance(v[:155], targets, tr), mean_distance(v[:155], targets, va), f.stem))
    return sorted(rows, key=lambda r: (np.isnan(r[0]), r[0]))


def write_rank_bank(vced_dir, targets, folder, grades, out=OUT / "rank_bank.json"):
    """Save rank_bank() with the c11 reference and provenance, so the numbers in the docs can be reproduced."""
    tr, va = split(targets)
    c11 = full(clip(s.base_params()))
    doc = dict(targets=str(folder), grades=list(grades), train_pitches=tr, valid_pitches=va,
               c11=dict(train=mean_distance(c11, targets, tr), valid=mean_distance(c11, targets, va)),
               voices=[dict(name=n, train=a, valid=v) for a, v, n in rank_bank(vced_dir, targets)])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1))
    return doc


def mutate(parent, rng, sigma):
    return clip(s.mutate(full(parent), rng, sigma))


def random_point(rng):
    return clip(s.random_point(rng))


def run(evaluate_many, out, tag, seeds, workers, rng_seed, min_gain=0.02, plateau_min=5.0, max_min=15.0,
        clock=time.monotonic, say=print):
    out.mkdir(parents=True, exist_ok=True)
    path, logf = out / f"{tag}.jsonl", out / f"{tag}.trajectory.log"
    cache = ax.load_cache(path)
    rng = np.random.default_rng(rng_seed + len(cache))
    stop = Plateau(clock, max_min * 60, plateau_min * 60, min_gain)

    def note(line):
        with logf.open("a") as f:
            f.write(line + "\n")
        say(line)

    def submit(points):
        todo = list({s.key(q): q for q in map(clip, points) if s.key(q) not in cache}.values())
        for r in evaluate_many(todo):
            cache[r["key"]] = r
            with path.open("a") as f:
                f.write(json.dumps(r) + "\n")
        good = [r for r in cache.values() if not np.isnan(r["train"])]
        best = min(good, key=lambda r: r["train"])
        reason = stop.update(best["train"])
        note(f"{stop.elapsed():6.0f}s n={len(cache)} best train {best['train']:.3f} valid {best['valid']:.3f}")
        return reason

    note(f"start cached {len(cache)} workers {workers}")
    reason = submit(seeds + [random_point(rng) for _ in range(600)]) if len(cache) < 100 else None
    while reason is None:
        good = sorted((r for r in cache.values() if not np.isnan(r["train"])), key=lambda r: r["train"])[:12]
        sigma = 0.25 - 0.18 * min(1.0, stop.elapsed() / stop.max_s)
        reason = submit([mutate(good[int(rng.integers(len(good)))]["params"], rng, sigma) for _ in range(workers * 24)])
    note(f"end reason: {reason}; {len(cache)} total")
    return cache


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", type=Path, required=True)
    ap.add_argument("--grades", default="good")
    ap.add_argument("--tag", default="dryfit")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-minutes", type=float, default=15.0)
    ap.add_argument("--rank-bank", type=Path, default=None, help="rank the raw .vced voices of a folder and write rank_bank.json")
    a = ap.parse_args()
    grades = tuple(a.grades.split(","))
    if a.rank_bank:
        targets = load_targets(a.targets, grades)
        write_rank_bank(a.rank_bank, targets, a.targets, grades)
        return
    with ProcessPoolExecutor(a.workers) as ex:
        many = lambda pts: list(ex.map(evaluate, [(a.targets, grades, p) for p in pts], chunksize=4))
        run(many, OUT, a.tag, seed_points(b.MK2 / "scratch" / "search_other"), a.workers, a.seed, max_min=a.max_minutes)


if __name__ == "__main__":
    main()
