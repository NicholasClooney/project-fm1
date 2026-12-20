"""Second restart of the 'other' stem voice search, scored AFTER the r4-08 reverb (cached, resumable).

    nohup uv run python -m candidates.search_other_reverb --seed-from SRC.jsonl --stem STEM.wav \
        --notes NOTES.json --workers 10 > scratch/search_other/other_reverb.out 2>&1 &

search_other scores the dry layer. The listener hears it through the hall reverb (r4-08: rt60 2.5 s,
wet 0.9, FM1 CCs only), so here each point is rendered, run through that reverb, and only then
RMS matched and scored against the Demucs 'other' stem: the voice is optimised under the right
space. Seeds are the top SEEDS points of an earlier search_other cache; a fresh cache is primed
with them (re-scored under the reverb), a resumed one just continues.
Stops at the hard wall cap (--max-minutes, default 120), or early on a plateau (best loss gained
less than --min-gain, default 0.005, in --plateau-minutes, default 30). Every evaluation is cached
in scratch/search_other/<tag>.jsonl by parameter hash; the start, the best-loss trajectory and the
end (evals, wall time, reason) go to scratch/search_other/<tag>.trajectory.log.
Like search_other the score is a ranking aid only, never a "% restored".
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import search as s
from . import search_other as so
from . import space as sp

TAG = "other_reverb"
SEEDS = 20
PARENTS = 20
HALL = sp.clip_params(dict(rt60=2.5, wet=0.9), True)  # r4-08 reverb: FM1 hall, no delay
PLATEAU_MIN_GAIN, PLATEAU_MINUTES, MAX_MINUTES = 0.005, 30.0, 120.0


class Plateau:
    """Says when to stop: wall cap reached, or best loss gained under min_gain over the last window.

    Call update(best_loss) after each batch; it returns None to go on, else the reason string.
    The clock is injected (seconds, monotonic) so tests advance it by hand."""

    def __init__(self, clock=time.monotonic, max_s=MAX_MINUTES * 60, window_s=PLATEAU_MINUTES * 60,
                 min_gain=PLATEAU_MIN_GAIN):
        self.clock, self.max_s, self.window_s, self.min_gain = clock, max_s, window_s, min_gain
        self.t0 = clock()
        self.history = []  # (elapsed s, best loss so far)

    def elapsed(self):
        return self.clock() - self.t0

    def update(self, best):
        t = self.elapsed()
        self.history.append((t, best))
        if t >= self.max_s:
            return f"wall cap {self.max_s / 60:.0f} min"
        old = [h for h in self.history if h[0] <= t - self.window_s]
        if old:  # needs a record a full window back
            then = old[-1][1]
            if then - best < self.min_gain:
                return f"plateau: gained {then - best:.4f} < {self.min_gain} in {self.window_s / 60:.0f} min"
        return None


def reverbed(dry):
    return sp.apply_space(dry, HALL)


_state = {}


def evaluate(args):
    samgir, stem, spec, p = args
    if "r" not in _state:
        _state["r"] = s.Renderer(samgir)
        _state["notes"] = so.load_notes(spec, _state["r"])
        _state["s"] = s.Scorer(so.load_stem(stem))
    return s.key(p), p, _state["s"].score(reverbed(_state["r"].layer(p, _state["notes"])))


def seed_points(src, n=SEEDS):
    cache = s.load_cache(Path(src))
    return [r["params"] for r in sorted(cache.values(), key=lambda r: r["loss"])[:n]]


def run(samgir, stem, spec, seed_src, workers, seed, tag, out=so.OUT, min_gain=PLATEAU_MIN_GAIN,
        plateau_min=PLATEAU_MINUTES, max_min=MAX_MINUTES, clock=time.monotonic, log=None):
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{tag}.jsonl"
    cache = s.load_cache(path)
    stamp = lambda: time.strftime("%Y-%m-%d %H:%M:%S")
    logf = out / f"{tag}.trajectory.log"

    def note(line):
        with logf.open("a") as f:
            f.write(line + "\n")
        print(line, flush=True)

    rng = np.random.default_rng(seed + len(cache))
    stop = Plateau(clock, max_min * 60, plateau_min * 60, min_gain)
    start_n = len(cache)
    note(f"start {stamp()} cached {start_n} workers {workers} cap {max_min:g} min "
         f"plateau {min_gain} in {plateau_min:g} min seeds {seed_src}")

    def submit(pool, points):
        todo = list({s.key(p): p for p in map(s.clip, points) if s.key(p) not in cache}.values())
        for k, p, sc in pool.map(evaluate, [(samgir, stem, spec, p) for p in todo], chunksize=4):
            cache[k] = dict(key=k, params=p, **sc)
            with path.open("a") as f:
                f.write(json.dumps(cache[k]) + "\n")
        best = min(cache.values(), key=lambda r: r["loss"])
        reason = stop.update(best["loss"])
        note(f"{stop.elapsed():6.0f}s n={len(cache)} new={len(cache) - start_n} best loss {best['loss']:.4f} "
             f"(lsd {best['lsd_db']:.1f} dB, onset {best['onset_corr']:.2f}, chroma {best['chroma_cos']:.2f})")
        return reason

    first, reason = None, None
    with ProcessPoolExecutor(workers) as pool:
        if not cache:
            reason = submit(pool, seed_points(seed_src))
            first = min(r["loss"] for r in cache.values())
        while reason is None:
            frac = min(1.0, stop.elapsed() / stop.max_s)
            sigma = 0.2 - 0.15 * frac
            top = sorted(cache.values(), key=lambda r: r["loss"])[:PARENTS]
            reason = submit(pool, [s.mutate(top[int(rng.integers(len(top)))]["params"], rng, sigma)
                                   for _ in range(workers * 24)])
    best = min(r["loss"] for r in cache.values())
    note(f"end {stamp()} reason: {reason}; evals {len(cache) - start_n} new, {len(cache)} total; "
         f"wall {stop.elapsed():.0f} s; best loss {best:.4f}" + (f" (seeds best {first:.4f})" if first else ""))
    return cache


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samgir", type=Path, default=so.b.MK2 / "scratch" / "samgir-agent")
    ap.add_argument("--stem", type=Path, required=True)
    ap.add_argument("--notes", required=True, help="'v7' or a worker-A notes JSON")
    ap.add_argument("--seed-from", type=Path, required=True, help="search_other cache (jsonl) to take the top 20 from")
    ap.add_argument("--tag", default=TAG)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-minutes", type=float, default=MAX_MINUTES)
    ap.add_argument("--plateau-minutes", type=float, default=PLATEAU_MINUTES)
    ap.add_argument("--min-gain", type=float, default=PLATEAU_MIN_GAIN)
    a = ap.parse_args()
    run(a.samgir, a.stem, a.notes, a.seed_from, a.workers, a.seed, a.tag, min_gain=a.min_gain,
        plateau_min=a.plateau_minutes, max_min=a.max_minutes)


if __name__ == "__main__":
    main()
