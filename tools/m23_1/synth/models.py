"""Five competing parametric models of the first hit (modal, additive, FM, noise+resonators, hybrid).

Pure synthesis: numpy and scipy only, no access to the reference audio. Every model renders from a
small parameter dict (a few dozen numbers, no sample data, no per-frame tables). A render returns
(low, high): the sub branch (<~300 Hz, centred) and everything else (panned right-heavy, as in the
source). Spec rows are (name, lo, hi, x0); x0 is only the fit's starting guess.
"""
import numpy as np
from scipy.signal import lfilter, sosfilt

SR = 22050
N = 2866  # 130 ms, the length of the reference hit
T = np.arange(N) / SR
PAN_LOW = (1.0, 1.0)
PAN_HIGH = (0.5, 1.5)  # mean 1.0, so mono = low + high

MODE_F = [279, 430, 589, 864, 1464, 1827, 2083, 3286, 4600, 6200, 8200]


def rise(t, t0, tr):
    u = np.clip((t - t0) / max(tr, 1e-6), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def trap(t, t0, r, hold, fall):
    """Smooth trapezoid: rises over r from t0, holds, falls over fall (seconds)."""
    return rise(t, t0, r) * (1.0 - rise(t, t0 + r + hold, fall))


def gate(t, t0, tau, tr=0.0007):
    """Fast rise at t0 then exponential decay with time constant tau."""
    return rise(t, t0, tr) * np.exp(-np.maximum(t - t0, 0.0) / max(tau, 1e-5))


def glide_phase(f0, f1, tau):
    f = f1 + (f0 - f1) * np.exp(-T / max(tau, 1e-5))
    return 2 * np.pi * np.cumsum(f) / SR


def bandpass_sos(f, q):
    f = float(np.clip(f, 20, SR * 0.45))
    w = 2 * np.pi * f / SR
    al = np.sin(w) / (2 * q)
    b = np.array([al, 0, -al])
    a = np.array([1 + al, -2 * np.cos(w), 1 - al])
    return np.concatenate([b / a[0], a / a[0]])[None, :]


def noise(seed):
    return np.random.default_rng(seed).standard_normal(N)


def sub_branch(p):
    """Sub tone shared by every model: gliding sine under a smooth trapezoid."""
    ph = glide_phase(p["sf0"], p["sf1"], p["stg"] * 1e-3)
    env = trap(T, p["st0"] * 1e-3, p["sr"] * 1e-3, p["sh"] * 1e-3, p["sfl"] * 1e-3)
    return 10 ** p["sa"] * env * np.sin(ph)


SUB_SPECS = [("sf0", 50, 80, 59), ("sf1", 50, 80, 64), ("stg", 5, 200, 40), ("sa", -1.6, 0, -0.6),
             ("st0", 0, 12, 4), ("sr", 2, 60, 25), ("sh", 0, 90, 40), ("sfl", 5, 90, 30)]


def _mode_specs(freqs, decay0=15, start0=14):
    rows = []
    for k, f in enumerate(freqs):
        rows += [(f"f{k}", f * 0.94, f * 1.06, f), (f"a{k}", -3.5, 0, -1.5 - 0.12 * k),
                 (f"d{k}", 2, 70, decay0), (f"s{k}", 8, 30, start0)]
    return rows


class Model:
    name = ""
    specs = []

    def render(self, p, seed=0):
        raise NotImplementedError

    @classmethod
    def names(cls):
        return [s[0] for s in cls.specs]


class Modal(Model):
    """Struck-object modes: decaying sinusoids at inharmonic frequencies, one shared strike time."""
    name = "modal"
    specs = SUB_SPECS + _mode_specs(MODE_F)

    def render(self, p, seed=0):
        high = np.zeros(N)
        for k in range(len(MODE_F)):
            ph = 2 * np.pi * p[f"f{k}"] * T + 1.3 * k
            high += 10 ** p[f"a{k}"] * gate(T, p[f"s{k}"] * 1e-3, p[f"d{k}"] * 1e-3) * np.sin(ph)
        return sub_branch(p), high


ADD_F = [279, 430, 589, 864, 1464, 1827, 2083, 3286]
ADD_T = np.array([0.0, 0.012, 0.035, 0.085, 0.13])  # breakpoint times after the strike (s)


class Additive(Model):
    """Independent partials, each with its own gliding frequency and piecewise-linear dB envelope."""
    name = "additive"
    specs = SUB_SPECS + [("ts", 10, 20, 14)]
    for _k, _f in enumerate(ADD_F):
        specs = specs + [(f"f{_k}", _f * 0.94, _f * 1.06, _f), (f"g{_k}", 0.9, 1.1, 1.0),
                         (f"p{_k}", -60, 0, -22 - 2 * _k), (f"q{_k}", -70, 0, -32 - 2 * _k),
                         (f"r{_k}", -80, 0, -45 - 2 * _k), (f"u{_k}", -90, 0, -70)]
    specs = specs + [("hb", -60, 0, -30), ("hq", -80, 0, -45), ("hr", -90, 0, -60), ("hf", 3500, 6000, 4500),
                     ("hs", 1.2, 2.2, 1.6)]

    def render(self, p, seed=0):
        high = np.zeros(N)
        ts = p["ts"] * 1e-3
        tt = T - ts
        on = rise(T, ts, 0.0008)
        for k in range(len(ADD_F)):
            db = np.interp(tt, ADD_T, [p[f"p{k}"], p[f"q{k}"], p[f"r{k}"], p[f"u{k}"], p[f"u{k}"] - 10])
            f = p[f"f{k}"] * (1 + (p[f"g{k}"] - 1) * np.clip(tt / 0.13, 0, 1))
            ph = 2 * np.pi * np.cumsum(f) / SR + 0.9 * k
            high += on * 10 ** (db / 20) * np.sin(ph)
        # dense high comb of partials sharing one envelope (brightness without noise)
        db = np.interp(tt, ADD_T, [p["hb"], p["hq"], p["hr"], p["hr"] - 10, p["hr"] - 20])
        for j in range(14):
            f = p["hf"] * p["hs"] ** (j / 4.0 - 0.5) * (1 + 0.013 * ((j * 7) % 5))
            high += on * 10 ** (db / 20) * 0.35 * np.sin(2 * np.pi * f * T + 2.1 * j)
        return sub_branch(p), high


class FM(Model):
    """Four two-operator FM pairs: sub, body, bright, air. Index decays give the brightness change."""
    name = "fm"
    specs = SUB_SPECS + [("m1", 0.5, 4, 1.0), ("i1", 0, 3, 0.4), ("ti1", 5, 120, 30)]
    for _n, (_fc, _ra, _a) in {2: (430, (0.5, 4), -1.2), 3: (1500, (0.7, 7), -1.8), 4: (4500, (1, 9), -2.2)}.items():
        specs = specs + [(f"fc{_n}", _fc * 0.5, _fc * 1.6, _fc), (f"m{_n}", _ra[0], _ra[1], 1.4),
                         (f"i{_n}", 0, 9, 2.5), (f"ti{_n}", 2, 80, 15), (f"a{_n}", -3.5, 0, _a),
                         (f"ta{_n}", 2, 80, 20), (f"s{_n}", 8, 30, 14)]

    def render(self, p, seed=0):
        ph = glide_phase(p["sf0"], p["sf1"], p["stg"] * 1e-3)
        idx = p["i1"] * np.exp(-T / (p["ti1"] * 1e-3))
        env = trap(T, p["st0"] * 1e-3, p["sr"] * 1e-3, p["sh"] * 1e-3, p["sfl"] * 1e-3)
        low = 10 ** p["sa"] * env * np.sin(ph + idx * np.sin(p["m1"] * ph))
        high = np.zeros(N)
        for n in (2, 3, 4):
            s = p[f"s{n}"] * 1e-3
            ph = 2 * np.pi * p[f"fc{n}"] * T
            idx = p[f"i{n}"] * np.exp(-np.maximum(T - s, 0) / (p[f"ti{n}"] * 1e-3))
            high += 10 ** p[f"a{n}"] * gate(T, s, p[f"ta{n}"] * 1e-3) * np.sin(ph + idx * np.sin(p[f"m{n}"] * ph))
        return low, high


RES_F = [280, 430, 590, 870, 1500, 2100, 3300]


class NoiseRes(Model):
    """Noise burst through a parallel resonator bank, plus a highpassed noise click and a sub resonator."""
    name = "noise_res"
    specs = [("ns", 8, 22, 14), ("nt", 1, 20, 5), ("rs", 0, 10, 3), ("rt", 0.3, 8, 2),
             ("qf", 50, 80, 62), ("qq", 4, 60, 12), ("qa", -1.5, 1, -0.2), ("qt", 10, 120, 70),
             ("qd", 10, 120, 28), ("qs", 0, 12, 4), ("qr", 2, 60, 25),
             ("ca", -3, 0, -1.3), ("ct", 1, 30, 6), ("chp", 500, 4000, 1500), ("clp", 3000, 10500, 7000),
             ("cs", 8, 30, 15)]
    for _k, _f in enumerate(RES_F):
        specs = specs + [(f"f{_k}", _f * 0.94, _f * 1.06, _f), (f"q{_k}", 3, 80, 25),
                         (f"a{_k}", -3, 1, -1.0 - 0.1 * _k), (f"d{_k}", 3, 80, 25)]

    def render(self, p, seed=0):
        n = noise(seed)
        ns = p["ns"] * 1e-3
        exc = n * gate(T, ns, p["nt"] * 1e-3, 0.0003)
        high = np.zeros(N)
        for k in range(len(RES_F)):
            y = sosfilt(bandpass_sos(p[f"f{k}"], p[f"q{k}"]), exc)
            high += 10 ** p[f"a{k}"] * y * gate(T, ns, p[f"d{k}"] * 1e-3, 0.0008)
        # click: noise, band-limited by one-pole high and low pass
        c = n[::-1] * gate(T, p["cs"] * 1e-3, p["ct"] * 1e-3, 0.0003)
        a_lp = np.exp(-2 * np.pi * p["clp"] / SR)
        a_hp = np.exp(-2 * np.pi * p["chp"] / SR)
        c = lfilter([1 - a_lp], [1, -a_lp], c)
        c = c - lfilter([1 - a_hp], [1, -a_hp], c)
        high += 10 ** p["ca"] * c
        # sub body: a high-Q resonator excited by its own soft noise burst
        qs = p["qs"] * 1e-3
        e = noise(seed + 101) * gate(T, qs, p["rt"] * 1e-3, p["rs"] * 1e-3 + 1e-4)
        low = sosfilt(bandpass_sos(p["qf"], p["qq"]), e) * 10 ** p["qa"] * trap(T, qs, p["qr"] * 1e-3, p["qt"] * 1e-3, p["qd"] * 1e-3)
        return low * 8.0, high


class Hybrid(Model):
    """Sub sine with pitch glide, four struck modes, a body resonance and a darkening noise click."""
    name = "hybrid"
    HM = [279, 430, 589, 864]
    specs = SUB_SPECS + _mode_specs(HM) + [
        ("na", -3, 0, -1.4), ("nt", 2, 60, 12), ("ns", 8, 30, 14), ("fc0", 1000, 11000, 8000),
        ("fci", 300, 6000, 1200), ("tb", 3, 80, 15), ("ba", -3, 0, -1.4), ("bf", 250, 900, 430),
        ("bq", 1, 12, 3), ("bt", 3, 80, 25)]
    FCS = np.geomspace(250, 10500, 10)

    def render(self, p, seed=0):
        n = noise(seed)
        high = np.zeros(N)
        for k in range(len(self.HM)):
            ph = 2 * np.pi * p[f"f{k}"] * T + 1.3 * k
            high += 10 ** p[f"a{k}"] * gate(T, p[f"s{k}"] * 1e-3, p[f"d{k}"] * 1e-3) * np.sin(ph)
        # noise with a cutoff that sweeps down over time: cross-fade fixed one-pole lowpasses
        fc = p["fci"] + (p["fc0"] - p["fci"]) * np.exp(-np.maximum(T - p["ns"] * 1e-3, 0) / (p["tb"] * 1e-3))
        pos = np.interp(np.log(fc), np.log(self.FCS), np.arange(len(self.FCS)))
        banks = []
        for f in self.FCS:
            a = np.exp(-2 * np.pi * f / SR)
            banks.append(lfilter([1 - a], [1, -a], n))
        banks = np.array(banks)
        i0 = np.clip(np.floor(pos).astype(int), 0, len(self.FCS) - 2)
        w = pos - i0
        sw = banks[i0, np.arange(N)] * (1 - w) + banks[i0 + 1, np.arange(N)] * w
        a = np.exp(-2 * np.pi * 250 / SR)
        sw = sw - lfilter([1 - a], [1, -a], sw)  # keep the click out of the sub range
        high += 10 ** p["na"] * 2.0 * sw * gate(T, p["ns"] * 1e-3, p["nt"] * 1e-3, 0.0003)
        # body resonance: broad bandpass on a noise burst
        body = sosfilt(bandpass_sos(p["bf"], p["bq"]), noise(seed + 7) * gate(T, p["ns"] * 1e-3, 0.004, 0.0003))
        high += 10 ** p["ba"] * 3.0 * body * gate(T, p["ns"] * 1e-3, p["bt"] * 1e-3, 0.0008)
        return sub_branch(p), high


MODELS = {m.name: m for m in (Modal(), Additive(), FM(), NoiseRes(), Hybrid())}


def defaults(model):
    return {s[0]: s[3] for s in model.specs}


def to_stereo(low, high):
    L = low * PAN_LOW[0] + high * PAN_HIGH[0]
    R = low * PAN_LOW[1] + high * PAN_HIGH[1]
    return np.stack([L, R], 1)
