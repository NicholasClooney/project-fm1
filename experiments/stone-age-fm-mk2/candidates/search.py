"""Background parameter search for an FM layer on top of the c06 anchor (emu).

    uv run python -m candidates.search [--minutes 25] [--workers 4] [--seed 1]
    nohup uv run python -m candidates.search --minutes 25 > scratch/search/run.log 2>&1 &

Every evaluation is appended to scratch/search/evals.jsonl keyed by the SHA-1 of the
canonical parameter JSON, so a rerun resumes from the cache and never re-renders a point.
Every candidate is the anchor c06 (Mix7 without Air: groove, drums, bass, a reference_only
sample mix) plus one FM layer for the Air/lead role, built from the V7 Air MIDI notes. Only the
layer is searched. Search: seeded random sampling, then a (mu+lambda) evolution strategy (CMA-ES is not in the
uv env, and no new dependencies are added). Objective: see docs/technical/candidates.md,
"Parameter search". The score is a distance to the original window, lower is closer. It is a
ranking aid for this search only, never a "% restored".
"""
import argparse
import hashlib
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import stft

from . import build as b

SEARCH = b.MK2 / "scratch" / "search"
BASE_LEVELS = [74, 80, 69, 58, 40, 28]  # organ-darker output levels, chunks OP6..OP1
BASE_COARSE = [0, 1, 1, 2, 3, 4]

# name: (low, high, kind, base). kind f=float, i=int
SPACE = {
    **{f"lvl{i}": (0, 99, "i", BASE_LEVELS[i]) for i in range(6)},
    **{f"coarse{i}": (0, 8, "i", BASE_COARSE[i]) for i in range(6)},
    "detune": (0, 7, "f", 1.0),        # steps either side of the centre 7
    "feedback": (0, 7, "i", 0),
    "sustain": (30, 99, "i", 99),      # EG level 2 and 3
    "decay_rate": (20, 99, "i", 99),   # EG rate 2 (ignored while sustain is 99)
    "release": (30, 99, "i", 80),      # EG rate 4
    "air_dur": (0.3, 4.0, "f", 1.5),
    "oct_gain": (0.0, 0.8, "f", 0.0),
    "layer_gain": (0.3, 0.9, "f", 0.6),  # layer RMS relative to the anchor RMS
}
DISCRETE_RARE = {k for k in SPACE if k.startswith("coarse")}


def base_params():
    return {k: v[3] for k, v in SPACE.items()}


def key(p):
    return hashlib.sha1(json.dumps(p, sort_keys=True).encode()).hexdigest()[:16]


def clip(p):
    q = {}
    for k, (lo, hi, kind, _) in SPACE.items():
        v = min(hi, max(lo, p[k]))
        q[k] = int(round(v)) if kind == "i" else round(float(v), 3)
    return q


def make_voice(p):
    v = bytearray((b.VOICES / "organ-darker.vced").read_bytes())
    for i in range(6):
        o = i * 21
        v[o + 16] = p[f"lvl{i}"]
        v[o + 18] = p[f"coarse{i}"]
        d = int(round(p["detune"] * (1 if i % 2 == 0 else -1)))
        v[o + 20] = max(0, min(14, 7 + d))
        v[o + 1] = p["decay_rate"]
        v[o + 5] = v[o + 6] = p["sustain"]
        v[o + 3] = p["release"]
    v[135] = p["feedback"]
    return bytes(v)


class Renderer:
    """Anchor c06 plus one FM layer for the Air role."""

    def __init__(self, samgir):
        tracks = b.midi_tracks(samgir / "V7" / "Mix7.mid")
        self.air = b.midi_notes(tracks[1])
        mix7 = b.window(b.read_mono(samgir / "V7" / "Mix7.wav"), 0)
        self.air_stem = b.window(b.read_mono(samgir / "V7" / "Air.wav"), 0)
        self.anchor = mix7 - self.air_stem

    def layer(self, p, notes=None):
        """notes: [(tick, key, dur_ticks, velocity)] at b.TICKS_PER_SEC; default the V7 Air track."""
        notes = notes or self.air
        up = [(t, k + 12, d, v) for t, k, d, v in notes]
        voice = make_voice(p)
        a = b.match(b.emu_render(notes, voice, p["air_dur"], b.SECONDS), 1)
        if p["oct_gain"] > 0.01:
            a = a + p["oct_gain"] * b.match(b.emu_render(up, voice, p["air_dur"], b.SECONDS), 1)
        return b.match(a, b.rms(self.anchor) * p["layer_gain"])

    def render(self, p, notes=None):
        return self.anchor + self.layer(p, notes)


# ---- objective ---------------------------------------------------------------
SIZES = (512, 1024, 2048, 4096)
BANDS = 48


def band_matrix(n):
    f = np.fft.rfftfreq(n, 1 / b.SR)
    edges = np.geomspace(60, 9000, BANDS + 1)
    m = np.zeros((BANDS, len(f)))
    for i in range(BANDS):
        m[i, (f >= edges[i]) & (f < edges[i + 1])] = 1
    m /= np.maximum(m.sum(1, keepdims=True), 1)
    return m


def spectra(x):
    out = {}
    for n in SIZES:
        _, _, z = stft(x, b.SR, nperseg=n, noverlap=n * 3 // 4)
        out[n] = (np.abs(z) ** 2).T  # frames x bins (power)
    return out


def chroma(power4096):
    f = np.fft.rfftfreq(4096, 1 / b.SR)
    sel = (f >= 55) & (f <= 2000)
    pc = np.round(12 * np.log2(f[sel] / 440.0) + 9).astype(int) % 12
    c = np.zeros((power4096.shape[0], 12))
    for k in range(12):
        c[:, k] = power4096[:, sel][:, pc == k].sum(1)
    return c / (np.linalg.norm(c, axis=1, keepdims=True) + 1e-12)


class Scorer:
    def __init__(self, original, air_stem=None, depth_db=30):
        self.mats = {n: band_matrix(n) for n in SIZES}
        self.ref_rms = b.rms(original)
        self.ref = self.features(original)
        self.mask = np.ones(BANDS, bool)  # bands the added layer lives in
        if air_stem is not None:
            p = (spectra(air_stem)[2048] @ self.mats[2048].T).mean(0)
            self.mask = 10 * np.log10(p + 1e-12) > 10 * np.log10(p.max()) - depth_db

    def features(self, x):
        x = b.match(x, self.ref_rms) if hasattr(self, "ref_rms") else x
        sp = spectra(x)
        db = {n: 10 * np.log10(sp[n] @ self.mats[n].T + 1e-10) for n in SIZES}
        s = np.maximum(np.diff(db[1024], axis=0), 0).sum(1)
        return dict(db=db, onset=s, chroma=chroma(sp[4096]))

    def score(self, x):
        f = self.features(x)
        lsd = []
        for n in SIZES:
            floor = self.ref["db"][n].max() - 80
            d = np.maximum(f["db"][n], floor) - np.maximum(self.ref["db"][n], floor)
            lsd.append(np.abs(d[:, self.mask]).mean())
        lsd = float(np.mean(lsd))
        k = min(len(f["onset"]), len(self.ref["onset"]))
        oc = float(np.corrcoef(f["onset"][:k], self.ref["onset"][:k])[0, 1])
        k = min(len(f["chroma"]), len(self.ref["chroma"]))
        ch = float((f["chroma"][:k] * self.ref["chroma"][:k]).sum(1).mean())
        return dict(loss=lsd / 10 + (1 - oc) + (1 - ch), lsd_db=lsd, onset_corr=oc, chroma_cos=ch)


_state = {}


def evaluate(args):
    samgir, p = args
    if "r" not in _state:
        _state["r"] = Renderer(samgir)
        orig = b.window(b.decode_original(samgir / "upload" / "sabgm_t0.ogg",
                                          SEARCH / f"_t0_{id(_state)}.wav"))
        (SEARCH / f"_t0_{id(_state)}.wav").unlink()
        _state["s"] = Scorer(orig, _state["r"].air_stem)
    return key(p), p, _state["s"].score(_state["r"].render(p))


# ---- search -----------------------------------------------------------------
def load_cache(path):
    cache = {}
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            cache[r["key"]] = r
    return cache


def mutate(parent, rng, sigma):
    q = dict(parent)
    for k, (lo, hi, kind, _) in SPACE.items():
        if rng.random() < (0.08 if k in DISCRETE_RARE else 0.35):
            if k in DISCRETE_RARE:
                q[k] = int(rng.integers(lo, hi + 1))
            else:
                q[k] = q[k] + rng.normal() * sigma * (hi - lo)
    return clip(q)


def random_point(rng):
    return clip({k: rng.uniform(lo, hi) for k, (lo, hi, _, _) in SPACE.items()})


def run(samgir, minutes, workers, seed):
    SEARCH.mkdir(parents=True, exist_ok=True)
    path = SEARCH / "evals.jsonl"
    cache = load_cache(path)
    rng = np.random.default_rng(seed + len(cache))
    t0, budget = time.time(), minutes * 60
    print(f"resume with {len(cache)} cached evaluations", flush=True)

    def submit(pool, points):
        todo = [clip(p) for p in points]
        todo = list({key(p): p for p in todo if key(p) not in cache}.values())
        for k, p, s in pool.map(evaluate, [(samgir, p) for p in todo]):
            cache[k] = dict(key=k, params=p, **s)
            with path.open("a") as f:
                f.write(json.dumps(cache[k]) + "\n")
        best = min(cache.values(), key=lambda r: r["loss"], default=None)
        if best:
            print(f"{time.time() - t0:6.0f}s n={len(cache)} best loss {best['loss']:.3f} "
                  f"(lsd {best['lsd_db']:.1f} dB, onset {best['onset_corr']:.2f}, "
                  f"chroma {best['chroma_cos']:.2f})", flush=True)

    with ProcessPoolExecutor(workers) as pool:
        submit(pool, [base_params()])
        if len(cache) < 80:
            submit(pool, [random_point(rng) for _ in range(256)])
        while time.time() - t0 < budget:
            frac = (time.time() - t0) / budget
            sigma = 0.25 - 0.18 * frac
            top = sorted(cache.values(), key=lambda r: r["loss"])[:8]
            submit(pool, [mutate(top[int(rng.integers(len(top)))]["params"], rng, sigma)
                          for _ in range(workers * 16)])
    print("done", len(cache), "evaluations", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samgir", type=Path, default=b.MK2 / "scratch" / "samgir-agent")
    ap.add_argument("--minutes", type=float, default=25)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    run(a.samgir, a.minutes, a.workers, a.seed)


if __name__ == "__main__":
    main()
