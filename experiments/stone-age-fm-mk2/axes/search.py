"""Layer search that optimises each axis separately and reports a Pareto set (cached, resumable, background).

    nohup uv run python -m axes.search --workers 10 > scratch/axes/run.out 2>&1 &

Same voice space as candidates.search plus the hall reverb (rt60, wet) and a gain. Each generation
mutates four parent groups, one per axis (the best points on that axis alone), and a fifth group
sampled from the Pareto front. Every evaluation is cached by parameter hash in scratch/axes/<tag>.jsonl
(one JSON line per point: params, the four scores, details); the start, per-axis bests and the end go to
<tag>.trajectory.log. Stops at the wall cap or when the sum of the four per-axis bests gains under
--min-gain in --plateau-minutes (candidates.search_other_reverb.Plateau, injected clock in tests).
Scores rank candidates; they are not quality (see docs/technical/per-axis-scores.md).
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from candidates import build as b
from candidates import build_round4 as r4
from candidates import search as s
from candidates.search_other_reverb import Plateau

from . import pareto, params as pm
from . import scores as sc
from . import stereo

OUT = b.MK2 / "scratch" / "axes"
STEM = b.MK2 / "scratch" / "search_other" / "other_t0_window.wav"
NOTES = b.MK2 / "scratch" / "search_other" / "other_raw_notes.json"
SEED_CACHES = ("other_raw.jsonl", "other_reverb.jsonl")
SEEDS, RANDOM_START, PER_GROUP, GROUP_TOP = 20, 600, 6, 12
MIN_GAIN, PLATEAU_MIN, MAX_MIN = 0.05, 20.0, 120.0


def load_notes(path=NOTES):
    rows = json.loads(Path(path).read_text())
    return rows["notes"] if isinstance(rows, dict) else rows


def load_context(samgir=r4.SAMGIR, stem=STEM, notes=NOTES):
    """(Renderer, Target, notes in ticks). The rest of the mix (original minus stem) feeds the exposure test."""
    tmp = b.MK2 / "scratch" / f"_o_axes_{id(object())}.wav"
    orig = stereo.decode_lr(samgir / "upload" / "sabgm_t0.ogg", tmp)
    tmp.unlink()
    st = stereo.load_stem_lr(stem)
    raw = load_notes(notes)
    return s.Renderer(samgir), sc.Target(st, raw, rest=orig - st), sc.to_ticks(raw)


_state = {}


def evaluate(p):
    """Worker entry: one point -> cache row."""
    if "ctx" not in _state:
        _state["ctx"] = load_context()
    r, t, notes = _state["ctx"]
    scores, det = sc.score_all(t, pm.heard(r, p, notes))
    return dict(key=pm.key(p), params=p, scores={k: float(v) for k, v in scores.items()}, details=det)


def load_cache(path):
    cache = {}
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            r = json.loads(line)
            cache[r["key"]] = r
    return cache


def seeds(src_dir):
    """Top SEEDS voice points of each earlier cache, with the r4-08 hall and gain 0."""
    out = []
    for name in SEED_CACHES:
        path = Path(src_dir) / name
        if path.exists():
            rows = sorted(s.load_cache(path).values(), key=lambda r: r["loss"])[:SEEDS]
            out += [pm.with_extras(r["params"]) for r in rows]
    return out


def vced_seeds(*dirs):
    """Seed points from every .vced voice in the given folders (the repo's voices, plus any FM1 factory
    voices dropped into scratch/axes/seed_voices), each with the hall reverb."""
    out = []
    for d in dirs:
        for f in sorted(Path(d).glob("*.vced")):
            data = f.read_bytes()
            if len(data) >= 136:
                out.append(pm.with_extras(pm.from_vced(data)))
    return out


def dryfit_seeds(path, n=SEEDS):
    """The n best voices (by train distance) of an axes.dryfit cache, with the hall reverb and gain 0."""
    rows = [r for r in load_cache(path).values() if r["train"] == r["train"]] if Path(path).exists() else []
    return [pm.with_extras({**s.base_params(), **r["params"]}) for r in sorted(rows, key=lambda r: r["train"])[:n]]


def usable(rows):
    return [r for r in rows if not any(np.isnan(v) for v in r["scores"].values())]


def best_sum(rows):
    return sum(min(r["scores"][a] for r in usable(rows)) / pareto.STEP[a] for a in sc.AXES)


def next_points(cache, front_rows, rng, sigma, per_group=PER_GROUP):
    """Mutants of the per-axis best groups and of the Pareto front."""
    rows = usable(cache.values())
    groups = list(pareto.axis_best(rows, GROUP_TOP).values())
    groups.append(front_rows if front_rows else rows[:GROUP_TOP])
    pts = []
    for g in groups:
        for _ in range(per_group):
            pts.append(pm.mutate(g[int(rng.integers(len(g)))]["params"], rng, sigma))
    return pts


def run(evaluate_many, out, tag, seed_points, workers, seed, min_gain=MIN_GAIN, plateau_min=PLATEAU_MIN,
        max_min=MAX_MIN, clock=time.monotonic, stamp=lambda: time.strftime("%Y-%m-%d %H:%M:%S"), say=print):
    """evaluate_many(points) -> rows. Returns the cache. All I/O under out; the clock is injected."""
    out.mkdir(parents=True, exist_ok=True)
    path, logf = out / f"{tag}.jsonl", out / f"{tag}.trajectory.log"
    cache = load_cache(path)
    rng = np.random.default_rng(seed + len(cache))
    stop = Plateau(clock, max_min * 60, plateau_min * 60, min_gain)
    start_n = len(cache)

    def note(line):
        with logf.open("a") as f:
            f.write(line + "\n")
        say(line)

    note(f"start {stamp()} cached {start_n} workers {workers} cap {max_min:g} min plateau {min_gain} in {plateau_min:g} min")
    state = {"front": pareto.front(usable(cache.values())) if cache else []}

    def submit(points):
        todo = list({pm.key(q): q for q in map(pm.clip, points) if pm.key(q) not in cache}.values())
        fresh = evaluate_many(todo)
        for r in fresh:
            cache[r["key"]] = r
            with path.open("a") as f:
                f.write(json.dumps(r) + "\n")
        rows = usable(cache.values())
        state["front"] = pareto.front(state["front"] + usable(fresh)) if state["front"] else pareto.front(rows)
        total = best_sum(rows)
        reason = stop.update(total)
        bests = {a: min(r["scores"][a] for r in rows) for a in sc.AXES}
        note(f"{stop.elapsed():6.0f}s n={len(cache)} new={len(cache) - start_n} front {len(state['front'])} best "
             + " ".join(f"{a} {v:.3f}" for a, v in bests.items()) + f" sum {total:.3f}")
        return reason

    reason = None
    if len(cache) < 100:
        reason = submit(seed_points + [pm.random_point(rng) for _ in range(RANDOM_START)])
    while reason is None:
        frac = min(1.0, stop.elapsed() / stop.max_s)
        reason = submit(next_points(cache, state["front"], rng, 0.2 - 0.15 * frac, PER_GROUP * workers))
    note(f"end {stamp()} reason: {reason}; {len(cache) - start_n} new, {len(cache)} total; wall {stop.elapsed():.0f} s")
    return cache


def pool_runner(workers):
    ex = ProcessPoolExecutor(workers)
    return ex, (lambda pts: list(ex.map(evaluate, pts, chunksize=4)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="axes")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-minutes", type=float, default=MAX_MIN)
    ap.add_argument("--plateau-minutes", type=float, default=PLATEAU_MIN)
    ap.add_argument("--dryfit", type=Path, nargs="*", default=[], help="dryfit caches whose best voices seed the search")
    ap.add_argument("--min-gain", type=float, default=MIN_GAIN)
    a = ap.parse_args()
    ex, many = pool_runner(a.workers)
    with ex:
        pts = seeds(b.MK2 / "scratch" / "search_other") + vced_seeds(b.VOICES, OUT / "seed_voices")
        for f in a.dryfit:
            pts += dryfit_seeds(f)
        run(many, OUT, a.tag, pts, a.workers, a.seed, a.min_gain,
            a.plateau_minutes, a.max_minutes)


if __name__ == "__main__":
    main()
