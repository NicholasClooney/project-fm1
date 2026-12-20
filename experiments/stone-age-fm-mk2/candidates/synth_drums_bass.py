"""Fit FM drums and bass (emu voices, no source samples) to the Demucs stems of the t0 window.

From experiments/stone-age-fm-mk2 (see docs/research/synthetic-anchor.md):

    nohup uv run python -m candidates.synth_drums_bass search --target kick --minutes 20 > scratch/synth_db/kick.log 2>&1 &
    uv run python -m candidates.synth_drums_bass build

Targets: kick, snare, hat (drums stem, one voice per hit class) and bass (bass stem, cleaned
notes). Every evaluation is cached in scratch/synth_db/<target>.jsonl by parameter hash, so
reruns resume. Search = seeded random sampling then a (mu+lambda) evolution strategy, one
process per target. Losses are distances (lower is closer), never "% restored".
"""
import argparse
import hashlib
import json
import time
import wave
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, stft

from . import build as b
from . import search as s

OUT = b.MK2 / "scratch" / "synth_db"
SCR = b.MK2.parents[2]  # repo scratch/ (worktrees live next to each other)
M28A = SCR / "m28-a" / "experiments" / "stone-age-fm-mk2" / "scratch"
M281C = SCR / "m28-1-c" / "experiments" / "stone-age-fm-mk2" / "scratch"
STEMS = M28A / "stems" / "9de06cf91ee0cd43" / "stems"  # sabgm_t0 htdemucs
CLEANED_BASS = M281C / "cleaned" / "sabgm_t0" / "bass-a5f09d837d82.json"
SAMGIR = M281C / "samgir-agent"
T0_WAV = M28A / "stems" / "wav" / "sabgm_t0.wav"
TARGETS = ("kick", "snare", "hat", "bass")
HIT_SECONDS = {"kick": 0.45, "snare": 0.30, "hat": 0.15}
NLEN = 0.6  # seconds rendered per template hit


# ---- audio helpers ------------------------------------------------------------
def load_window(path, start=b.START):
    """Window of a wav (any rate, stereo ok) as mono float at 22050 Hz."""
    with wave.open(str(path)) as w:
        sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        x = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float64) / 32768.0
    x = x.reshape(-1, ch).mean(1)
    if sr != b.SR:
        g = np.gcd(sr, b.SR)
        x = resample_poly(x, b.SR // g, sr // g)
    return x[start:start + b.N]


def cleaned_bass_notes(path=CLEANED_BASS):
    """Cleaned bass notes inside the window as (tick, key, ticks, vel), window-relative."""
    t0 = b.START / b.SR
    k = b.TICKS_PER_SEC
    out = []
    for n in json.loads(Path(path).read_text())["notes"]:
        st = n["start_s"] - t0
        if 0 <= st < b.SECONDS:
            out.append((round(st * k), int(n["midi"]), round(n["dur_s"] * k), int(n["vel"])))
    return sorted(out)


# ---- voice parameters -----------------------------------------------------------
def _space(kind):
    sp = {"alg": (0, 31, "i", 4), "fb": (0, 7, "i", 3)}
    if kind == "bass":
        sp["dur"] = (0.4, 1.6, "f", 1.0)
    else:
        sp["key"] = (12, 96, "i", 48)
        sp["pl"] = (0, 99, "i", 50)   # pitch EG start level (50 = no sweep)
        sp["pr"] = (10, 99, "i", 90)  # pitch EG rate
    for i in range(6):
        sp[f"o{i}_lvl"] = (0, 99, "i", 70 if i < 2 else 30)
        sp[f"o{i}_coarse"] = (0, 8 if kind == "bass" else 31, "i", 1)
        sp[f"o{i}_fine"] = (0, 99, "i", 0)
        sp[f"o{i}_fixed"] = (0, 0 if kind == "bass" else 1, "i", 0)
        sp[f"o{i}_att"] = (70, 99, "i", 95)
        sp[f"o{i}_dec"] = (30 if kind == "bass" else 40, 99, "i", 70)
        sp[f"o{i}_sus"] = (0, 99 if kind == "bass" else 30, "i", 0)
    return sp


SPACES = {t: _space("bass" if t == "bass" else "drum") for t in TARGETS}


def clip(p, space):
    q = {}
    for k, (lo, hi, kind, _) in space.items():
        v = min(hi, max(lo, p[k]))
        q[k] = int(round(v)) if kind == "i" else round(float(v), 3)
    return q


def key(p):
    return hashlib.sha1(json.dumps(p, sort_keys=True).encode()).hexdigest()[:16]


def make_voice(p, bass=False):
    v = bytearray(155)
    for i in range(6):
        o = i * 21
        v[o:o + 4] = bytes((p[f"o{i}_att"], p[f"o{i}_dec"], p[f"o{i}_dec"], 70 if not bass else 60))
        v[o + 4:o + 8] = bytes((99, p[f"o{i}_sus"], p[f"o{i}_sus"], 0))
        v[o + 8] = 39
        v[o + 15] = 4 if bass else 0  # key velocity sensitivity
        v[o + 16] = p[f"o{i}_lvl"]
        v[o + 17] = p[f"o{i}_fixed"]
        v[o + 18] = p[f"o{i}_coarse"]
        v[o + 19] = p[f"o{i}_fine"]
        v[o + 20] = 7
    pr, pl = (99, 50) if bass else (p["pr"], p["pl"])
    v[126:130] = bytes((pr, 99, 99, 99))
    v[130:134] = bytes((50, 50, 50, pl))
    v[134], v[135], v[136] = p["alg"], p["fb"], 1
    v[141], v[144] = 1, 24
    v[145:155] = b"synthdb   "
    return bytes(v)


def render_hit(p, seconds=NLEN):
    """One drum hit at 22050 Hz from a drum voice."""
    import emu
    ev = [(0.0, "on", p["key"], 100), (0.04, "off", p["key"], 0)]
    a = emu.render([dict(voice=make_voice(p), channel=0, events=ev)], seconds, sr=44100)
    return resample_poly(a[:, 0].astype(np.float64), 1, 2)


def render_bass(p, notes, seconds=b.SECONDS):
    return b.emu_render(notes, make_voice(p, True), p["dur"], seconds)


# ---- objectives -----------------------------------------------------------------
SLICES = ((0, 0.02), (0.02, 0.06), (0.06, 0.12), (0.12, 0.25))
HITBANDS = 40


def _hit_bands():
    f = np.fft.rfftfreq(2048, 1 / b.SR)
    e = np.geomspace(40, 9000, HITBANDS + 1)
    m = np.zeros((HITBANDS, len(f)))
    for i in range(HITBANDS):
        m[i, (f >= e[i]) & (f < e[i + 1])] = 1
    return m / np.maximum(m.sum(1, keepdims=True), 1)


_HB = _hit_bands()


def hit_features(x):
    """Per time slice: level (dB re the whole hit) and band spectrum (dB re slice power)."""
    tot = np.sum(x[:int(0.3 * b.SR)] ** 2) + 1e-12
    lv, sp = [], []
    for a, z in SLICES:
        seg = x[int(a * b.SR):int(z * b.SR)]
        pw = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 2048)) ** 2 if len(seg) else np.zeros(1025)
        bands = _HB @ pw
        lv.append(10 * np.log10(np.sum(seg ** 2) / tot + 1e-9))
        sp.append(10 * np.log10(bands / (bands.sum() + 1e-12) + 1e-9))
    return np.array(lv), np.array(sp)


def hit_loss(x, ref):
    lv, sp = hit_features(x)
    rlv, rsp = ref
    lvl = np.abs(np.maximum(lv, -50) - np.maximum(rlv, -50)).mean()
    w = np.maximum(rlv, -50) > -40  # weigh slices that carry energy in the target
    w = w if w.any() else np.ones(len(w), bool)
    spl = np.abs(np.maximum(sp, -50) - np.maximum(rsp, -50))[w].mean()
    return float((lvl + spl) / 10)


class BandScorer(s.Scorer):
    """search.Scorer with bands from 30 Hz to 6 kHz so bass fundamentals count."""

    def __init__(self, ref, lo=30, hi=6000):
        self.mats = {}
        for n in s.SIZES:
            f = np.fft.rfftfreq(n, 1 / b.SR)
            e = np.geomspace(lo, hi, s.BANDS + 1)
            m = np.zeros((s.BANDS, len(f)))
            for i in range(s.BANDS):
                m[i, (f >= e[i]) & (f < e[i + 1])] = 1
            self.mats[n] = m / np.maximum(m.sum(1, keepdims=True), 1)
        self.ref_rms = b.rms(ref)
        self.ref = self.features(ref)
        self.mask = np.ones(s.BANDS, bool)


# ---- drum hits ---------------------------------------------------------------
def detect_hits(x, thr=3.0, gap=0.05):
    """Onsets (s) from spectral flux of the drums stem."""
    _, _, z = stft(x, b.SR, nperseg=512, noverlap=384)
    mag = np.log1p(np.abs(z) * 50)
    flux = np.maximum(np.diff(mag, axis=1), 0).sum(0)
    hop = 128 / b.SR
    base = max(np.median(flux) + thr * np.median(np.abs(flux - np.median(flux))), 0.1 * flux.max())
    hits, last = [], -1
    for i in range(1, len(flux) - 1):
        if flux[i] > base and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1] and (i - last) * hop >= gap:
            hits.append(i * hop)
            last = i
    return hits


def classify(x, t):
    """kick / snare / hat from the spectral centroid of 50 ms after the onset."""
    seg = x[int(t * b.SR):int((t + 0.05) * b.SR)]
    if len(seg) < 64:
        return "hat", 0.0
    p = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    f = np.fft.rfftfreq(len(seg), 1 / b.SR)
    c = float((p * f).sum() / (p.sum() + 1e-12))
    # 350 / 900 Hz: this stem is tonal low percussion, so "hat" means the brightest hits
    return ("kick" if c < 350 else "snare" if c < 900 else "hat"), c


def hits_by_class(x):
    out = {"kick": [], "snare": [], "hat": []}
    for t in detect_hits(x):
        cls, _ = classify(x, t)
        out[cls].append(t)
    return out


def hit_template(x, times):
    """Mean features over the stem segments of one class (each RMS-normalised)."""
    feats = []
    for t in times:
        seg = x[int(t * b.SR):int((t + NLEN) * b.SR)]
        seg = np.pad(seg, (0, max(0, int(NLEN * b.SR) - len(seg))))
        feats.append(hit_features(seg))
    return np.mean([f[0] for f in feats], 0), np.mean([f[1] for f in feats], 0)


# ---- search --------------------------------------------------------------------
def make_objective(target):
    if target == "bass":
        stem = load_window(STEMS / "bass.wav")
        notes = cleaned_bass_notes()
        sc = BandScorer(stem)
        rms_ref = b.rms(stem)

        def f(p):
            x = render_bass(p, notes)
            if b.rms(x) < 1e-6:
                return {"loss": 9.0}
            return sc.score(b.match(x, rms_ref))
        return f
    x = load_window(STEMS / "drums.wav")
    times = hits_by_class(x)[target]
    ref = hit_template(x, times)

    def f(p):
        h = render_hit(p)
        if b.rms(h) < 1e-6:
            return {"loss": 9.0}
        return {"loss": hit_loss(h, ref)}
    return f


def load_cache(path):
    cache = {}
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                cache[r["key"]] = r
    return cache


def sample(space, rng):
    return clip({k: (rng.integers(lo, hi + 1) if kind == "i" else rng.uniform(lo, hi))
                 for k, (lo, hi, kind, _) in space.items()}, space)


def mutate(p, space, rng, frac):
    q = dict(p)
    for k, (lo, hi, kind, _) in space.items():
        if rng.random() < 0.25:
            q[k] = p[k] + rng.normal(0, frac * (hi - lo))
    return clip(q, space)


def search(target, minutes, seed):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{target}.jsonl"
    cache = load_cache(path)
    space = SPACES[target]
    rng = np.random.default_rng(seed + len(cache))
    obj = make_objective(target)
    end = time.time() + minutes * 60
    n_new = 0

    def ev(p):
        nonlocal n_new
        k = key(p)
        if k in cache:
            return
        r = dict(key=k, params=p, **obj(p))
        cache[k] = r
        n_new += 1
        with open(path, "a") as fh:
            fh.write(json.dumps(r) + "\n")

    t_start = time.time()
    while time.time() < end:
        frac_t = (time.time() - t_start) / max(end - t_start, 1)
        ranked = sorted(cache.values(), key=lambda r: r["loss"])
        if len(cache) < 300 or rng.random() < 0.15:
            ev(sample(space, rng))
        else:
            parent = ranked[int(rng.integers(0, min(8, len(ranked))))]["params"]
            ev(mutate(parent, space, rng, 0.25 - 0.18 * frac_t))
        if n_new % 200 == 0 and n_new:
            print(f"{target} evals={len(cache)} best={min(r['loss'] for r in cache.values()):.4f}", flush=True)
    best = min(cache.values(), key=lambda r: r["loss"])
    print(f"{target} done evals={len(cache)} best={best['loss']:.4f}", flush=True)


def best_params(target):
    cache = load_cache(OUT / f"{target}.jsonl")
    if not cache:
        raise FileNotFoundError(f"no search results for {target} in {OUT}")
    return min(cache.values(), key=lambda r: r["loss"])


# ---- assembling ------------------------------------------------------------------
def place_hits(x_stem, hits, voices, seconds=b.SECONDS):
    """Drum track: each detected hit plays its class voice, gain from the stem's 80 ms RMS."""
    y = np.zeros(b.N)
    for cls, times in hits.items():
        h = render_hit(voices[cls])
        n = int(HIT_SECONDS[cls] * b.SR)
        h = h[:n] * np.linspace(1, 0, n) ** 0.5
        ref80 = int(0.08 * b.SR)
        hr = b.rms(h[:ref80]) + 1e-9
        for t in times:
            i = int(t * b.SR)
            g = b.rms(x_stem[i:i + ref80]) / hr
            seg = h[:max(0, b.N - i)]
            y[i:i + len(seg)] += g * seg
    return y


def drum_track(voices):
    x = load_window(STEMS / "drums.wav")
    return place_hits(x, hits_by_class(x), voices), x


def rendered_track(kind, params):
    if kind == "bass":
        return render_bass(params["bass"], cleaned_bass_notes())
    return drum_track({k: params[k] for k in HIT_SECONDS})[0]


def full_loss(x, stem):
    return {k: round(float(v), 4) for k, v in BandScorer(stem).score(b.match(x, b.rms(stem))).items()}


def assemble():
    """The synthetic anchor: c06 (Dry sample + groove) with Hands and Low replaced by the fit."""
    best = {t: best_params(t) for t in TARGETS}
    params = {t: best[t]["params"] for t in TARGETS}
    drums, drums_stem = drum_track(params)
    bass = render_bass(params["bass"], cleaned_bass_notes())
    bass_stem = load_window(STEMS / "bass.wav")
    v7 = {n: b.window(b.read_mono(SAMGIR / "V7" / f"{n}.wav"), 0) for n in ("Dry", "Hands", "Low", "Mix7", "Air")}
    sample_db = v7["Hands"] + v7["Low"]
    ratio = b.rms(bass_stem) / (b.rms(drums_stem) + 1e-9)  # bass:drums level as in the stems
    d = b.match(drums, 1.0)
    bs = b.match(bass, ratio)
    db = (d + bs) * (b.rms(sample_db) / b.rms(d + bs))  # same combined level as the sample groove
    drums_s, bass_s = d * (b.rms(db) / b.rms(d + bs)), bs * (b.rms(db) / b.rms(d + bs))
    c06 = v7["Mix7"] - v7["Air"]
    cand = v7["Dry"] + db
    orig = load_window(T0_WAV)
    sc = BandScorer(orig, 40, 9000)
    losses = {
        "drums_fm_vs_stem": full_loss(drums, drums_stem),
        "drums_sample_Hands_vs_stem": full_loss(v7["Hands"], drums_stem),
        "bass_fm_vs_stem": full_loss(bass, bass_stem),
        "bass_sample_Low_vs_stem": full_loss(v7["Low"], bass_stem),
        "mix_c06_vs_original": {k: round(float(v), 4) for k, v in sc.score(c06).items()},
        "mix_synthetic_vs_original": {k: round(float(v), 4) for k, v in sc.score(cand).items()},
        "hit_loss": {t: round(best[t]["loss"], 4) for t in HIT_SECONDS},
        "bass_search_loss": round(best["bass"]["loss"], 4),
        "hit_counts": {k: len(v) for k, v in hits_by_class(drums_stem).items()},
    }
    peak = np.abs(cand).max()
    k = min(1.0, 0.97 / peak)
    return cand * k, params, losses, (drums_s * k, bass_s * k)


def build(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cand, params, losses, (d, bs) = assemble()
    b.write(out / "synthetic-anchor.wav", cand)
    b.write(out / "synth-drums.wav", d)
    b.write(out / "synth-bass.wav", bs)
    (out / "synthetic-anchor.params.json").write_text(json.dumps(dict(
        window=dict(start_sample=b.START, sr=b.SR, seconds=b.SECONDS),
        note="Dry stays the V7 sample part (reference_only); drums and bass are emu FM voices, no source samples",
        voices=params, losses=losses), indent=1))
    return losses


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("search")
    sp.add_argument("--target", choices=TARGETS, required=True)
    sp.add_argument("--minutes", type=float, default=20)
    sp.add_argument("--seed", type=int, default=1)
    bp = sub.add_parser("build")
    bp.add_argument("--out", type=Path, default=b.MK2 / "scratch" / "synthetic-anchor")
    a = ap.parse_args()
    if a.cmd == "search":
        search(a.target, a.minutes, a.seed)
    else:
        print(json.dumps(build(a.out), indent=1))


if __name__ == "__main__":
    main()
