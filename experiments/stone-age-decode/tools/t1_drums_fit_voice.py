"""Search an FM1 (DX7) voice for one drum sound of t1, against isolated hits of the original.

    python -I tools/t1_drums_fit_voice.py <sabgm_t1.wav> <classes.json> <out folder> <class name>...
                                          [--evals 6000] [--restarts 6] [--background layer.wav]

A class names its isolated hits (bar, step, length, pitch band). The search
starts from the loudest spectral peaks of the first hit (for a class marked
`"fixed"`, every other restart puts the operators on fixed pitches, for metal
and noise) and changes one DX7 parameter at a time, keeping what lowers the mel distance to the hits inside
the band, and what keeps the voice from ringing on after the hit. The
distance is blind to level: loudness is set later, per note,
by t1_drums_transcribe.py. --background names a render of the voices fitted
so far; it is added to the candidate before comparing, for sounds that never
play alone. Writes <out>/<name>.json (parameters, distance) and <name>.syx.
See docs/research/t1-synth-drums.md.
"""
import argparse
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_drums_lib as lib

OUTSIDE_WEIGHT = 1.0  # distance added per dB of energy outside the class's band
PEAK_WEIGHT = 8.0  # dB of distance for a peak distance of 1
TAIL_WEIGHT = 0.3  # distance added per dB a voice rings on above the limits below
TAIL = ((0.08, 25.0), (0.25, 45.0))  # (seconds after the compared stretch or the key-up, dB below the peak)
FREE_GATE = 0.25  # seconds the key of a free-ringing voice is held, as in the kit
FINE = (4096, 256, 240)  # window, hop and band count of the peak comparison
PRE = 384  # samples of the original kept before the grid position of a hit
OP_RANGE = dict(ol=(0, 99), mode=(0, 1), coarse=(0, 31), fine=(0, 99), det=(0, 14), r1=(45, 99), r2=(15, 99),
                r3=(15, 99), r4=(30, 99), l2=(0, 99), l3=(0, 99))
GLOBAL_RANGE = dict(fb=(0, 7), note=(24, 108), shift=(-20, 20), peg_r1=(20, 99), peg_r2=(20, 99),
                    peg_l4=(20, 80), peg_l1=(20, 80))
STATE = {}


def freq_to_op(f, note):
    """Ratio-mode coarse and fine that come closest to f Hz when playing note."""
    ratio = f / (440 * 2 ** ((note - 69) / 12))
    best = None
    for coarse in range(32):
        base = coarse or 0.5
        fine = int(round((ratio / base - 1) * 100))
        if 0 <= fine <= 99:
            err = abs(base * (1 + fine / 100) / ratio - 1)
            if best is None or err < best[0]:
                best = (err, coarse, fine)
    return (best[1], best[2]) if best else (1, 0)


def peaks_of(x, lo, hi, count):
    """The loudest spectral peaks (Hz, dB) of a hit inside a band."""
    n = 1 << 16
    seg = x[:4096] * np.hanning(min(len(x), 4096))
    s = 20 * np.log10(np.abs(np.fft.rfft(seg, n)) + 1e-9)
    f = np.fft.rfftfreq(n, 1 / lib.SR)
    idx = [i for i in range(2, len(s) - 2) if lo <= f[i] <= hi and s[i] >= s[i - 12:i + 13].max()]
    idx = sorted(idx, key=lambda i: -s[i])
    out = []
    for i in idx:
        if all(abs(f[i] - g) > 0.06 * g for g, _ in out):
            out.append((float(f[i]), float(s[i])))
        if len(out) == count:
            break
    return out


def seed(alg, partials, rng, sustain):
    """A starting voice with carriers on the measured partials."""
    low = min(f for f, _ in partials)
    note = int(np.clip(round(69 + 12 * np.log2(low / 0.75 / 440)), 24, 108))
    top = max(d for _, d in partials)
    carriers = lib.CARRIERS[alg]
    ops = [dict(lib.OP_OFF) for _ in range(6)]
    for o in ops:
        o.update(r1=99, r2=int(rng.integers(45, 75)), l2=int(rng.integers(40, 85)), r3=int(rng.integers(35, 65)),
                 l3=60 if sustain else 0, r4=60, l1=99, l4=0)
    for k, number in enumerate(carriers):
        f, d = partials[k % len(partials)]
        coarse, fine = freq_to_op(f, note)
        ops[number - 1].update(ol=int(np.clip(99 + (d - top) / 0.75, 40, 99)) if k < len(partials) else 0,
                               coarse=coarse, fine=fine)
    for number in range(1, 7):
        if number not in carriers:  # modulators: short and moderate, near a carrier's pitch
            f, _ = partials[int(rng.integers(len(partials)))]
            coarse, fine = freq_to_op(f * float(rng.choice([1.0, 1.41, 2.0, 3.5])), note)
            ops[number - 1].update(ol=int(rng.integers(40, 80)), coarse=coarse, fine=fine,
                                   r2=int(rng.integers(60, 90)), l2=int(rng.integers(0, 50)), l3=0)
    return dict(alg=alg, fb=int(rng.integers(0, 8)), note=note, shift=0, peg_r1=70, peg_r2=70, peg_l4=50, peg_l1=50,
                ops=ops)


def fixed_op(f):
    """Fixed-mode coarse and fine closest to f Hz: 10**coarse * 10**(fine / 100), in steps of 2.3 %."""
    coarse = int(np.clip(np.floor(np.log10(max(f, 1.0))), 0, 3))
    return coarse, int(np.clip(round(100 * np.log10(f / 10 ** coarse)), 0, 99))


def fixed_seed(alg, partials, rng):
    """A starting voice for metal and noise: carriers at fixed pitches on the measured partials,
    modulators at low fixed pitches, so each carrier grows a cluster of lines around it."""
    p = seed(alg, partials, rng, False)
    carriers = lib.CARRIERS[alg]
    for k, number in enumerate(carriers):
        coarse, fine = fixed_op(partials[k % len(partials)][0])
        p["ops"][number - 1].update(mode=1, coarse=coarse, fine=fine)
    for number in range(1, 7):
        if number not in carriers:
            coarse, fine = fixed_op(float(rng.uniform(40, 400)))
            p["ops"][number - 1].update(mode=1, coarse=coarse, fine=fine, ol=int(rng.integers(50, 85)),
                                        r2=int(rng.integers(40, 70)), l2=int(rng.integers(30, 80)))
    return p


def as_voice(p):
    """The voice dict t1_drums_lib.voice_bytes reads."""
    return dict(alg=p["alg"], fb=p["fb"], ops=p["ops"],
                peg=[p["peg_r1"], p["peg_r2"], 99, 99, p["peg_l1"], 50, 50, p["peg_l4"]])


def setup(wav, cls, background):
    """Cut the class's hits out of the original and precompute their features."""
    y, _ = sf.read(wav)
    mono = y.mean(1)
    bg = sf.read(background)[0].mean(1) if background else None
    hits = []
    for e in cls["hits"]:
        start = lib.hit_pos(e["bar"], e["step"]) - PRE
        n = PRE + int(e["len"] * lib.SR)
        seg = mono[start:start + n]
        # a drum head that is cut (sustain) holds its key as long as the hit; the others ring free
        gate = e.get("gate", e["len"] if cls.get("sustain") else cls.get("gate", FREE_GATE))
        item = dict(n=n, gate=gate, seg=seg, feats=[], rows=[], bg=[])
        for nfft, hop in lib.RES:
            item["feats"].append(lib.melpow(seg, nfft, hop))
            item["rows"].append(lib.band_rows(nfft, e.get("lo", cls["lo"]), e.get("hi", cls["hi"])))
            item["bg"].append(lib.melpow(bg[start:start + n], nfft, hop) if bg is not None else None)
        fine = lib.band_rows(FINE[0], e.get("lo", cls["lo"]), e.get("hi", cls["hi"]), FINE[2])
        item["fine_rows"] = fine
        item["fine"] = lib.melpow(seg, *FINE)[fine]
        item["fine_bg"] = lib.melpow(bg[start:start + n], *FINE)[fine] if bg is not None else None
        hits.append(item)
    band = (max(28.0, 0.8 * min(e.get("lo", cls["lo"]) for e in cls["hits"])),
            min(10800.0, 1.25 * max(e.get("hi", cls["hi"]) for e in cls["hits"])))
    STATE.update(hits=hits, emu=lib.load_emu(), cls=cls, mono=mono, band=band)


def loss(p):
    voice = lib.voice_bytes(as_voice(p))
    total = 0.0
    for h in STATE["hits"]:
        seconds = (h["n"] - PRE) / lib.SR
        x = lib.play(STATE["emu"], voice, p["note"], 100, seconds + 0.02, h["gate"])
        buf = np.zeros(h["n"])
        at = PRE + 16 * p["shift"]
        buf[at:] = x[:h["n"] - at]
        # what the voice plays outside its own band was not compared with anything: keep it small
        total += len(lib.RES) * STATE["cls"].get("outside_weight", OUTSIDE_WEIGHT) * max(
            0.0, lib.outside_db(x, *STATE["band"]) - STATE["cls"].get("outside_free_db", 0.3))
        total += len(lib.RES) * PEAK_WEIGHT * lib.peak_distance(h["fine"], lib.melpow(buf, *FINE)[h["fine_rows"]], h["fine_bg"])
        for k, (nfft, hop) in enumerate(lib.RES):
            d, _ = lib.spectral_distance(h["feats"][k], lib.melpow(buf, nfft, hop), h["bg"][k], h["rows"][k])
            total += d
    return total / (len(STATE["hits"]) * len(lib.RES))


def tail_excess(p):
    """dB by which the voice still rings after the stretch that was compared with the original.

    The original cannot say how a hit ends once the next hit covers it, so
    the search would be free to leave a voice ringing, or to let it swell
    again while its key is still down. Every drum of t1 is down 25 dB within
    80 ms and 45 dB within 250 ms of its end or its cut, and none grows.
    """
    voice = lib.voice_bytes(as_voice(p))
    worst = 0.0
    for h in STATE["hits"]:
        end = (h["n"] - PRE) / lib.SR  # a cut drum head: the key goes up here; the others ring on with the key down
        x = lib.play(STATE["emu"], voice, p["note"], 100, max(end, h["gate"]) + TAIL[-1][0] + 0.1, h["gate"])
        level = lambda t: 10 * np.log10(float((x[int(t * lib.SR):int((t + 0.03) * lib.SR)] ** 2).mean()) + 1e-14)
        peak = max(level(t) for t in np.arange(0.0, min(end, 0.09), 0.01))
        for after, down in TAIL:
            worst = max(worst, level(end + after) - (peak - down))
        last = level(end - 0.03)
        for t in np.arange(end, max(end, h["gate"]) + TAIL[-1][0], 0.03):
            worst = max(worst, level(t) - (last + 2.0))
    return worst


def search(args):
    wav, cls, background, alg, evals, seed_number = args
    if "hits" not in STATE:
        setup(wav, cls, background)
    rng = np.random.default_rng(seed_number)
    first = cls["hits"][0]
    start = lib.hit_pos(first["bar"], first["step"])
    partials = peaks_of(STATE["mono"][start:start + int(first["len"] * lib.SR)],
                        first.get("lo", cls["lo"]), first.get("hi", cls["hi"]), 6)
    if cls.get("partials"):
        partials = [tuple(x) for x in cls["partials"]]
    if cls.get("fixed") and (seed_number // 1000) % 2:  # every other restart starts from fixed pitches
        p = fixed_seed(alg, partials, rng)
    else:
        p = seed(alg, partials, rng, cls.get("sustain", False))
    cur = best = loss(p) + TAIL_WEIGHT * tail_excess(p)
    best_p = json.loads(json.dumps(p))
    keys = [("g", k) for k in GLOBAL_RANGE] + [(i, k) for i in range(6) for k in OP_RANGE]
    if not cls.get("glide", False):
        keys = [k for k in keys if not k[1].startswith("peg")]
    for it in range(evals):
        temp = 0.08 * (1 - it / evals)
        where, key = keys[int(rng.integers(len(keys)))]
        lo, hi = (GLOBAL_RANGE if where == "g" else OP_RANGE)[key]
        holder = p if where == "g" else p["ops"][where]
        old = holder[key]
        new = int(np.clip(old + int(rng.choice([-16, -8, -4, -2, -1, 1, 2, 4, 8, 16])), lo, hi))
        if new == old:
            continue
        holder[key] = new
        val = loss(p)
        chance = rng.random()
        if val < cur or chance < np.exp(-(val - cur) / max(temp, 1e-6)):
            val += TAIL_WEIGHT * tail_excess(p)  # the longer render, only for a change that would be kept
        if val < cur or chance < np.exp(-(val - cur) / max(temp, 1e-6)):
            cur = val
            if val < best:
                best, best_p = val, json.loads(json.dumps(p))
        else:
            holder[key] = old
    return best, best_p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("classes")
    ap.add_argument("out")
    ap.add_argument("names", nargs="+")
    ap.add_argument("--evals", type=int, default=6000)
    ap.add_argument("--restarts", type=int, default=6)
    ap.add_argument("--background")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    classes = {c["name"]: c for c in json.load(open(a.classes))["classes"]}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(a.wav, classes[n], a.background, alg, a.evals, 1000 * k + alg)
            for n in a.names for alg in classes[n].get("algs", [32, 5]) for k in range(a.restarts)]
    by_name = {}
    # one pool per class keeps STATE (the class's hits) valid inside each worker
    for name in a.names:
        mine = [j for j in jobs if j[1]["name"] == name]
        with mp.Pool(min(a.jobs, len(mine))) as pool:
            results = pool.map(search, mine)
        best, p = min(results, key=lambda r: r[0])
        by_name[name] = best
        p["name"] = name
        p["distance_db"] = round(best, 3)
        p["tried"] = sorted(round(r[0], 2) for r in results)
        (out / f"{name}.json").write_text(json.dumps(p, indent=1))
        (out / f"{name}.syx").write_bytes(lib.syx(lib.voice_bytes(as_voice(p), name=name.upper(), kvs=4)))
        print(name, "alg", p["alg"], "note", p["note"], "distance", round(best, 2), "dB; restarts", p["tried"], flush=True)


if __name__ == "__main__":
    main()
