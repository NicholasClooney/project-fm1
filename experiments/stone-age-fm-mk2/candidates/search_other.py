"""Background FM layer search scored against the Demucs 'other' stem (not the full mix).

    nohup uv run python -m candidates.search_other --minutes 20 --notes v7 > scratch/search_other/v7.log 2>&1 &

Same parameter space and operators as candidates.search (organ-darker based, 6 carriers). The
difference is the objective: the rendered layer alone, RMS-matched to the stem, is compared to
the Demucs htdemucs 'other' stem of the original window (spectral band distance, onset
correlation, chroma). The stem still contains Dry and bleed, so the score is a ranking aid only,
never a "% restored".
Notes: --notes v7 uses the V7 Air MIDI; --notes JSON uses a worker-A notes file (schema
start_s, dur_s, midi, vel). Every evaluation is cached in scratch/search_other/<tag>.jsonl by
the hash of the parameters, so reruns resume and never re-render a point.
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from . import build as b
from . import search as s

OUT = b.MK2 / "scratch" / "search_other"
STEMS = b.MK2 / "scratch" / "stems"
MIN_RMS_RATIO = 0.0  # the layer is always RMS matched; silence is impossible by construction


def load_stem(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float64) / 32768.0
    if x.ndim > 1:
        x = x.mean(1)
    if sr != b.SR:
        g = np.gcd(sr, b.SR)
        x = resample_poly(x, b.SR // g, sr // g)
    return np.pad(x, (0, max(0, b.N - len(x))))[:b.N]


def find_stem(stems=STEMS, name="other", original="original.wav"):
    for meta in sorted(Path(stems).glob("*/meta.json")):
        if Path(json.loads(meta.read_text())["input"]).name == original:
            return meta.parent / "stems" / f"{name}.wav"
    raise FileNotFoundError(f"no stems entry for {original} under {stems}")


def notes_from_json(path):
    """Worker-A schema [{start_s, dur_s, midi, vel}] to emu_render's (tick, key, ticks, vel)."""
    rows = json.loads(Path(path).read_text())
    rows = rows["notes"] if isinstance(rows, dict) else rows
    k = b.TICKS_PER_SEC
    return sorted((round(r["start_s"] * k), int(r["midi"]), round(r["dur_s"] * k), int(r["vel"]))
                  for r in rows)


def load_notes(spec, renderer):
    return renderer.air if spec == "v7" else notes_from_json(spec)


_state = {}


def evaluate(args):
    samgir, stem, spec, p = args
    if "r" not in _state:
        _state["r"] = s.Renderer(samgir)
        _state["notes"] = load_notes(spec, _state["r"])
        _state["s"] = s.Scorer(load_stem(stem))  # no mask: the whole stem is the target
    r = _state["r"]
    return s.key(p), p, _state["s"].score(r.layer(p, _state["notes"]))


def run(samgir, stem, spec, minutes, workers, seed, tag):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{tag}.jsonl"
    cache = s.load_cache(path)
    rng = np.random.default_rng(seed + len(cache))
    t0, budget = time.time(), minutes * 60
    print(f"resume with {len(cache)} cached evaluations", flush=True)

    def submit(pool, points):
        todo = list({s.key(p): p for p in map(s.clip, points) if s.key(p) not in cache}.values())
        for k, p, sc in pool.map(evaluate, [(samgir, stem, spec, p) for p in todo], chunksize=4):
            cache[k] = dict(key=k, params=p, **sc)
            with path.open("a") as f:
                f.write(json.dumps(cache[k]) + "\n")
        best = min(cache.values(), key=lambda r: r["loss"])
        print(f"{time.time() - t0:6.0f}s n={len(cache)} best loss {best['loss']:.3f} "
              f"(lsd {best['lsd_db']:.1f} dB, onset {best['onset_corr']:.2f}, "
              f"chroma {best['chroma_cos']:.2f})", flush=True)

    with ProcessPoolExecutor(workers) as pool:
        submit(pool, [s.base_params()])
        if len(cache) < 400:
            submit(pool, [s.random_point(rng) for _ in range(600)])
        while time.time() - t0 < budget:
            frac = (time.time() - t0) / budget
            sigma = 0.3 - 0.2 * frac
            top = sorted(cache.values(), key=lambda r: r["loss"])[:12]
            submit(pool, [s.mutate(top[int(rng.integers(len(top)))]["params"], rng, sigma)
                          for _ in range(workers * 24)])
    print("done", len(cache), "evaluations", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samgir", type=Path, default=b.MK2 / "scratch" / "samgir-agent")
    ap.add_argument("--stem", type=Path, default=None)
    ap.add_argument("--notes", default="v7", help="'v7' or a worker-A notes JSON")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    tag = a.tag or ("v7" if a.notes == "v7" else Path(a.notes).stem)
    run(a.samgir, a.stem or find_stem(), a.notes, a.minutes, a.workers, a.seed, tag)


if __name__ == "__main__":
    main()
