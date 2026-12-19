"""Four independent layers of the opening percussion hit, each rendered from a small JSON parameter file.

Time zero of every layer is the hit's click onset (the 25 % point of the above-300 Hz envelope, see
`analysis/source.py`). Each `render_*` returns a mono float array of `n` samples at `sr`.

    click  band-limited noise burst, fast decay, a few ms
    noise  band-limited noise tail, per-band decay (high bands die first)
    body   the resonant partials (a harmonic series on ~147 Hz in the source), each with its own decay
    sub    a gliding sine under a trapezoid gate (the source's bass voice, see the report)

No audio is read here. `render_noise`/`render_click` shape a seeded white noise with a log-frequency band
partition, each band with its own gain and decay: 2 numbers per band.
"""
import json
from pathlib import Path

import numpy as np

PARAMS = Path(__file__).resolve().parent / "params"
LAYERS = ("click", "noise", "body", "sub")


def load_params(name, folder=None):
    return json.loads(((Path(folder) if folder else PARAMS) / f"{name}.json").read_text())


def rise(t, t0, tr):
    u = np.clip((t - t0) / max(tr, 1e-9), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def tvec(n, sr):
    return np.arange(n) / sr


def gate_end(t, end_s, fade_s):
    """1 before `end_s`, smooth fall to 0 over `fade_s` (the source cuts its hit off hard at about 100 ms)."""
    if end_s is None:
        return np.ones_like(t)
    return 1.0 - rise(t, end_s, fade_s)


def band_weights(freqs, nodes):
    """Partition of unity over `freqs` (Hz): triangular in log frequency, one window per node centre."""
    lf = np.log(np.maximum(freqs, 1.0))
    c = np.log(np.asarray(nodes, float))
    w = np.zeros((len(c), len(freqs)))
    for k in range(len(c)):
        lo = c[k - 1] if k > 0 else None
        hi = c[k + 1] if k < len(c) - 1 else None
        up = np.ones_like(lf) if lo is None else np.clip((lf - lo) / (c[k] - lo), 0, 1)
        dn = np.ones_like(lf) if hi is None else np.clip((hi - lf) / (hi - c[k]), 0, 1)
        w[k] = np.where(lf <= c[k], up, dn)
    return w


def shaped_noise(n, sr, seed, nodes, fmax=10500.0, fmin=150.0):
    """Unit-variance white noise split into one signal per node band, band-limited to [fmin, fmax] Hz."""
    rng = np.random.default_rng(seed)
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / sr)
    w = band_weights(f, nodes) * ((f <= fmax) & (f >= fmin))
    return np.fft.irfft(spec[None, :] * w, n, axis=1)


def render_noiseband(p, n, sr):
    """Shared by `click` and `noise`: sum over nodes of band noise x level x exp(-t/tau) x rise x end gate."""
    t = tvec(n, sr)
    nodes = [b["f"] for b in p["bands"]]
    bands = shaped_noise(n, sr, p["seed"], nodes, p.get("fmax", 10500.0), p.get("fmin", 150.0))
    y = np.zeros(n)
    tr = p.get("rise_ms", 0.3) * 1e-3
    for b, sig in zip(p["bands"], bands):
        env = 10 ** (b["db"] / 20) * np.exp(-np.maximum(t, 0) / (b["tau_ms"] * 1e-3))
        y += sig * env
    y *= rise(t, 0.0, tr)
    y *= gate_end(t, None if p.get("end_ms") is None else p["end_ms"] * 1e-3, p.get("end_fade_ms", 5.0) * 1e-3)
    return y


def render_click(p, n, sr):
    return render_noiseband(p, n, sr)


def render_noise(p, n, sr):
    return render_noiseband(p, n, sr)


def render_body(p, n, sr):
    """Decaying partials: amplitude 10^(db/20) x exp(-(t/tau)^shape) x smooth rise, phase in radians."""
    t = tvec(n, sr)
    y = np.zeros(n)
    for m in p["modes"]:
        env = 10 ** (m["db"] / 20) * rise(t, 0.0, m.get("rise_ms", 1.0) * 1e-3)
        env = env * np.exp(-(np.maximum(t, 0) / (m["tau_ms"] * 1e-3)) ** m.get("shape", 1.0))
        y += env * np.sin(2 * np.pi * m["f"] * t + m.get("phase", 0.0))
    return y * gate_end(t, None if p.get("end_ms") is None else p["end_ms"] * 1e-3, p.get("end_fade_ms", 5.0) * 1e-3)


def render_sub(p, n, sr, f_scale=1.0):
    """Gliding sine (f0 to f1 with time constant) with a second harmonic, under a trapezoid gate.
    `t_on_ms` is relative to the click onset (negative: the bass note starts before the click)."""
    t = tvec(n, sr)
    f = p["f1"] + (p["f0"] - p["f1"]) * np.exp(-np.maximum(t - p["t_on_ms"] * 1e-3, 0) / (p["glide_ms"] * 1e-3))
    ph = 2 * np.pi * np.cumsum(f * f_scale) / sr + p.get("phase", 0.0)
    t_on = p["t_on_ms"] * 1e-3
    env = rise(t, t_on, p["rise_ms"] * 1e-3) * (1.0 - rise(t, t_on + p["rise_ms"] * 1e-3 + p["hold_ms"] * 1e-3, p["fall_ms"] * 1e-3))
    return 10 ** (p["db"] / 20) * env * (np.sin(ph) + 10 ** (p.get("h2_db", -60) / 20) * np.sin(2 * ph + p.get("h2_phase", 0.0)))


RENDER = {"click": render_click, "noise": render_noise, "body": render_body, "sub": render_sub}


def render_layer(name, params, n, sr, **kw):
    return RENDER[name](params, n, sr, **kw) if name == "sub" else RENDER[name](params, n, sr)


def render_hit(layer_params, n, sr, gains_db=None, sub_f_scale=1.0):
    """Sum of the layers named in `layer_params` (dict name -> params) with optional per-layer dB gains.
    Returns (mix, {name: signal}) so layers can be written out separately."""
    out = {}
    for name, p in layer_params.items():
        g = 10 ** ((gains_db or {}).get(name, 0.0) / 20)
        out[name] = g * (render_sub(p, n, sr, sub_f_scale) if name == "sub" else RENDER[name](p, n, sr))
    return sum(out.values()), out
