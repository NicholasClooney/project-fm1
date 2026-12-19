"""Resumable overnight runner: one job per (track or class, excerpt set), checkpointed as JSON.

A job function receives a `Job` and returns a dict with `params`, `scores`
(multi-dimensional, never collapsed), `evals`, `seed`. The runner records wall
time and failures (kept, not retried unless `--retry-failed`). Re-running skips
finished jobs, so killing the process loses at most the job in flight.
"""
from __future__ import annotations
import json
import time
import traceback
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable


@dataclass
class Job:
    id: str                      # unique, filename-safe
    kind: str                    # "track" (fine fit) or "class" (shared fit over excerpts)
    target: str                  # track id or instrument class
    excerpts: list[dict] = field(default_factory=list)
    seed: int = 0
    options: dict = field(default_factory=dict)


JobFn = Callable[[Job], dict]


def make_jobs(catalog: dict, tracks_first: tuple[str, ...] = ("sabgm_t0",), seeds=(0,)) -> list[Job]:
    """Marinas (t0) track jobs first, then one shared job per class and seed."""
    jobs = [Job(f"track-{t}-s{s}", "track", t, seed=s) for t in tracks_first for s in seeds]
    for cls, exs in catalog["classes"].items():
        for s in seeds:
            jobs.append(Job(f"class-{cls}-s{s}", "class", cls, excerpts=exs, seed=s))
    return jobs


class Runner:
    def __init__(self, out_dir: Path, fn: JobFn, clock=time.time):
        self.dir = Path(out_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.fn, self.clock = fn, clock
        self.log_path = self.dir / "run.log"

    def _path(self, job: Job) -> Path:
        return self.dir / f"{job.id}.json"

    def _log(self, msg: str):
        with open(self.log_path, "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")

    def status(self, job: Job) -> str | None:
        p = self._path(job)
        return json.loads(p.read_text())["status"] if p.exists() else None

    def run(self, jobs: list[Job], retry_failed: bool = False, deadline: float | None = None) -> dict:
        counts = {"done": 0, "failed": 0, "skipped": 0, "deferred": 0}
        for job in jobs:
            st = self.status(job)
            if st == "done" or (st == "failed" and not retry_failed):
                counts["skipped"] += 1
                continue
            if deadline is not None and self.clock() > deadline:
                counts["deferred"] += 1
                continue
            t0 = self.clock()
            rec = {"job": asdict(job), "started": t0}
            try:
                res = self.fn(job)
                rec.update(status="done", result=res)
                counts["done"] += 1
            except Exception as e:  # keep failures
                rec.update(status="failed", error=repr(e), trace=traceback.format_exc())
                counts["failed"] += 1
            rec["seconds"] = self.clock() - t0
            tmp = self._path(job).with_suffix(".tmp")
            tmp.write_text(json.dumps(rec, indent=1, default=float))
            tmp.replace(self._path(job))  # atomic: a kill never leaves a half checkpoint
            self._log(f"{job.id} {rec['status']} {rec['seconds']:.1f}s")
        return counts

    def results(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted(self.dir.glob("*.json"))]


if __name__ == "__main__":
    import argparse, importlib
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", default="scratch/marinas-lab/excerpts.json")
    ap.add_argument("--out", default="scratch/marinas-lab/overnight")
    ap.add_argument("--fn", required=True, help="module:function job implementation")
    ap.add_argument("--seeds", type=int, nargs="*", default=[0])
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--hours", type=float, default=None, help="stop starting jobs after this many hours")
    a = ap.parse_args()
    mod, fn = a.fn.split(":")
    cat = json.loads(Path(a.catalog).read_text())
    dl = time.time() + a.hours * 3600 if a.hours else None
    print(Runner(Path(a.out), getattr(importlib.import_module(mod), fn)).run(
        make_jobs(cat, seeds=tuple(a.seeds)), a.retry_failed, dl))
