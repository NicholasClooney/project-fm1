"""Two-level fit. Inner: per-component attack/tail gains by L-BFGS-B on cached STFTs (F's method).
Outer: small bounded search over physical timbre params; a changed param only re-renders and
re-transforms the components that use it. Notes marked unconfirmed are down-weighted in the fit.

The linear-mix surrogate and constants (1.04 limiter factor, floors, 1024/4096 windows, 9 kHz cap,
reg 4.5e-4) are F's, so F and G are fitted under the same objective."""
from __future__ import annotations
import json, os, time
from pathlib import Path
import numpy as np
from scipy import optimize
from .events import Score
from .params import TimbreParams, GAIN_BOUNDS
from .perf import Performance
from .registry import REGISTRY
from .render import Renderer, SR

T0 = .69                 # F's alignment of the recording to bar 0 (s)
BAR_S = 240 / 98
SIZES = (1024, 4096)
LIM = 1.04


def seg_samples(start_bar: float, bars: float, sr=SR):
    i = round((T0 + start_bar * BAR_S) * sr)
    return i, i + round(bars * BAR_S * sr)


def _spectrum(x, n, sr=SR):
    a = np.lib.stride_tricks.sliding_window_view(x, n)[::n // 4]
    return np.fft.rfft(a * np.hanning(n), axis=1)[:, 1:int(9000 * n / sr)] / n


def _floor(n):
    return .00023 * (1024 / n) ** .5


def fmetric(x, y):
    """F's loss: mean over two windows of log-magnitude MSE. Lower is better. Not a 'percent restored'."""
    out = []
    for n in SIZES:
        a, b, f = _spectrum(x, n), _spectrum(y, n), _floor(n)
        out.append(np.mean((np.log1p(abs(a) / f) - np.log1p(abs(b) / f)) ** 2))
    return float(np.mean(out))


class InnerFit:
    """Gain fit on one segment of the reference. Caches per-component STFT blocks."""

    def __init__(self, ref, score: Score, start_bar=0, bars=2, span=None, seed=98, perf=None, renderer=None,
                 gain_bounds=GAIN_BOUNDS, reg=.00045, maxiter=60, unconfirmed_weight=0.0):
        self.r = renderer or Renderer()
        self.score, self.seed, self.perf = score, seed, perf or Performance()
        self.i0, self.i1 = span if span else seg_samples(start_bar, bars)
        self.win = score.window(0, self.i1 / SR + .05)
        self.n = round(self.win.length * SR)
        seg = ref[self.i0:self.i1]
        self.bounds, self.reg, self.maxiter = gain_bounds, reg, maxiter
        self.targets = []
        for n in SIZES:
            f = _floor(n)
            self.targets.append((n, f, np.log1p(abs(_spectrum(seg, n)) / f)))
        self.uw = unconfirmed_weight
        self.weights = [self._frame_w(n) for n in SIZES] if unconfirmed_weight is not None and score.unconfirmed_spans() else None
        self.uw = unconfirmed_weight
        self.blocks: dict = {}
        self.cols: list = []
        self.evals = self.candidates = 0

    def _frame_w(self, n):
        starts = (self.i0 + np.arange(0, self.i1 - self.i0 - n + 1, n // 4)) / SR
        w = np.ones(len(starts))
        for a, b in self.score.unconfirmed_spans():
            w[(starts + n / SR > a) & (starts < b)] = self.uw
        return w

    def _block(self, comp, layer_name, arr, key):
        k = (comp.name, layer_name, key)
        if k not in self.blocks:
            seg = arr[self.i0:self.i1]
            self.blocks[k] = [(_spectrum(seg, n) * LIM).astype(np.complex64).ravel() for n in SIZES]
            if len(self.blocks) > 600:
                self.blocks.pop(next(iter(self.blocks)))
        return self.blocks[k]

    def fit(self, params: TimbreParams):
        """Return (params with fitted gains, data loss at optimum, n objective evals)."""
        self.candidates += 1
        parts = self.r.components(self.win, params, self.perf, self.seed)
        cols, fixed = [], [0 for _ in SIZES]
        names = []
        for inst in REGISTRY.instruments.values():
            for comp in inst.components:
                a, b = parts[comp.name]
                key = params.resolved(comp.all_uses)
                if comp.tail_tau:
                    names += list(comp.gain_names)
                    cols.append(self._block(comp, "a", a, key)); cols.append(self._block(comp, "b", b, key))
                else:
                    blk = self._block(comp, "a", a, key)
                    fixed = [f + inst.fixed_gain * params.gains.get(comp.name, 1.0) * x for f, x in zip(fixed, blk)]
        mats = [np.stack([c[s] for c in cols], 1) for s in range(len(SIZES))]
        fixed = [f if not np.isscalar(f) else 0 for f in fixed]
        ws = self.weights
        tg = [t[2].ravel() for t in self.targets]
        fl = [t[1] for t in self.targets]
        wflat = None
        if ws is not None:
            wflat = [np.repeat(w, m.shape[0] // len(w)) for w, m in zip(ws, mats)]
        cnt = [0]

        def obj(g):
            cnt[0] += 1
            val = self.reg * np.mean((g - 1) ** 2)
            grad = 2 * self.reg * (g - 1) / len(g)
            data = 0.0
            for s, (m, t, f) in enumerate(zip(mats, tg, fl)):
                z = m @ g.astype(np.complex64) + fixed[s]
                a = np.maximum(abs(z), 1e-12)
                e = np.log1p(a / f) - t
                w = wflat[s] if wflat else None
                if w is None:
                    d = .5 * np.mean(e ** 2); gg = (np.conj(z) * e / (a * (a + f))).astype(np.complex64).dot(m).real / len(t)
                else:
                    sw = w.sum() or 1.0
                    d = .5 * np.sum(w * e ** 2) / sw; gg = ((np.conj(z) * (w * e) / (a * (a + f))).astype(np.complex64)).dot(m).real / sw
                val += d; grad = grad + gg; data += d
            self._last = data
            return val, grad
        res = optimize.minimize(obj, np.ones(len(names)), jac=True, method="L-BFGS-B",
                                bounds=[self.bounds] * len(names), options={"maxiter": self.maxiter, "gtol": 1e-7})
        self.evals += cnt[0]
        obj(res.x)
        return params.with_gains(dict(zip(names, map(float, res.x)))), float(self._last), cnt[0]


def gain_boundary_hits(params: TimbreParams, bounds=GAIN_BOUNDS, tol=1e-3):
    return sorted(k for k, v in params.gains.items() if v <= bounds[0] + tol or v >= bounds[1] - tol)


def outer_search(inner: InnerFit, base: TimbreParams, names: list, budget: int, log_path: Path | None = None,
                 label: str = ""):
    """Powell search over normalised physical params in [0,1]; each candidate runs the inner gain fit.
    Appends every evaluation to log_path (JSONL); previous lines with the same label are replayed
    from memo so a killed run resumes without recomputing."""
    memo = {}
    if log_path and log_path.exists():
        for line in log_path.read_text().splitlines():
            d = json.loads(line)
            if d.get("label") == label:
                memo[tuple(d["x"])] = d["loss"]
    t0 = time.time(); count = [0]
    best = [np.inf, None, None]
    def f(x):
        x = np.clip(x, 0, 1)
        key = tuple(np.round(x, 6))
        if key in memo and best[1] is not None and False:
            return memo[key]
        p = base.from_vector(names, x)
        pg, loss, _ = inner.fit(p)
        count[0] += 1
        memo[key] = loss
        if loss < best[0]:
            best[:] = [loss, x.copy(), pg]
        if log_path:
            with open(log_path, "a") as fh:
                fh.write(json.dumps({"label": label, "i": count[0], "x": list(map(float, key)), "loss": loss,
                                     "t": round(time.time() - t0, 3)}) + "\n")
        return loss
    x0 = base.vector(names)
    f(x0)
    if names:
        optimize.minimize(f, x0, method="Powell", bounds=[(0, 1)] * len(names),
                          options={"maxfev": budget, "xtol": 1e-3, "ftol": 1e-6})
    best_p = base.from_vector(names, best[1]).with_gains(best[2].gains)
    return best_p, best[0], {"candidates": count[0], "seconds": time.time() - t0, "inner_evals": inner.evals}


def load_ref(path, sr=SR):
    """Reference loader that handles float32 WAVs (audio_io.load_mono does not). Mono float64."""
    from scipy.io import wavfile
    from scipy import signal
    rate, x = wavfile.read(path)
    if x.dtype.kind == "i":
        x = x.astype(float) / float(2 ** (8 * x.dtype.itemsize - 1))
    elif x.dtype.kind == "u":
        x = (x.astype(float) - 128) / 128
    x = x.astype(float)
    if x.ndim == 2:
        x = x.mean(1)
    return signal.resample_poly(x, sr, rate) if rate != sr else x


class MultiInner:
    """Shared timbre over several excerpts: each excerpt gets its own gains (levels differ), the outer
    loss is the mean. `fit` returns the params with gains of the first excerpt (gains per excerpt in .gains)."""

    def __init__(self, inners):
        self.inners = list(inners)
        self.gains = []
        self.evals = 0

    def fit(self, params):
        res = [i.fit(params) for i in self.inners]
        self.gains = [r[0].gains for r in res]
        self.evals = sum(i.evals for i in self.inners)
        return res[0][0], float(np.mean([r[1] for r in res])), sum(r[2] for r in res)

    @property
    def candidates(self):
        return self.inners[0].candidates


def fit_round(state: dict | None, inner, seed: int, budget_s: float = 30.0, names=None, top_k: int = 5,
              max_candidates: int | None = None, sigma0: float = .25, base: TimbreParams | None = None) -> dict:
    """One resumable search round. `state` is JSON-serialisable: {"round", "candidates": [{values, gains, loss}],
    "log": [...]}. Candidates are perturbations (Gaussian in normalised coordinates, width shrinking per
    round) of the current top-K; returns the new state with the best `top_k` (loss ascending, deduplicated).
    Same (state, seed, round, max_candidates) -> same candidates; budget_s only decides where it stops."""
    t0 = time.time()
    specs = REGISTRY.specs()
    names = list(names) if names else sorted(n for n, s in specs.items() if s.free)
    base = base or TimbreParams()
    state = json.loads(json.dumps(state)) if state else {"round": 0, "candidates": [], "log": []}
    rnd = state["round"]
    rng = np.random.default_rng([seed, rnd])
    pool = [TimbreParams(c["values"], c["gains"]) for c in state["candidates"]]
    if not pool:
        pool = [base]
        pg, loss, _ = inner.fit(base)
        state["candidates"] = [{"values": pg.values, "gains": pg.gains, "loss": loss}]
        pool = [pg]
    sigma = sigma0 * (0.8 ** rnd)
    n = 0
    cands = list(state["candidates"])
    while time.time() - t0 < budget_s and (max_candidates is None or n < max_candidates):
        parent = pool[int(rng.integers(len(pool)))]
        x = parent.vector(names)
        k = max(1, int(rng.integers(1, min(len(names), 6) + 1)))
        idx = rng.choice(len(names), size=k, replace=False)
        x[idx] = np.clip(x[idx] + rng.normal(0, sigma, size=k), 0, 1)
        child = parent.from_vector(names, x)
        pg, loss, _ = inner.fit(child)
        n += 1
        cands.append({"values": pg.values, "gains": pg.gains, "loss": loss})
    seen, keep = set(), []
    for c in sorted(cands, key=lambda c: c["loss"]):
        key = tuple(round(v, 4) for v in TimbreParams(c["values"]).resolved(names))
        if key not in seen:
            seen.add(key); keep.append(c)
    state["candidates"] = keep[:top_k]
    state["round"] = rnd + 1
    state["log"].append({"round": rnd, "seed": seed, "candidates": n, "seconds": round(time.time() - t0, 2),
                         "best": keep[0]["loss"]})
    return state
