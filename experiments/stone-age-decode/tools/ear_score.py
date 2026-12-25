"""Score a rebuild against the original with measures that were tested against the user's ear.

    scratch/venv/bin/python -I tools/ear_score.py pairs  [--set scratch/calibration-set] [--manifest calibration/pairs.json] [--json out.json]
    scratch/venv/bin/python -I tools/ear_score.py score  --track t1 --original-audio-bars 1-4,21-28 <render.wav> [more.wav]
                                                        [--set scratch/calibration-set] [--offset-bar 13] [--all-measures]

`pairs` runs every candidate measure over the pairs of the ear ledger (calibration/pairs.json)
and prints, per measure, whether it ranks each pair like the ear. `score` prints the combined
score of a render, per section and for the rebuilt bars.

Every number this tool prints is a closeness: HIGHER IS CLOSER, 100% = the original against
its own repeated bars, 0% = the original against other tracks of the shortlist. Bars that play
the recording itself are left out of every total. The score is a filter, not proof: it has
agreed with the ear on the few pairs the ledger holds, nothing more. See
docs/research/score-calibration.md.
"""
import argparse
import functools
import json
import sys
from pathlib import Path

import numpy as np

SR = 44100
DIRECTION = ("direction: HIGHER IS CLOSER. 100% = the original against its own repeated bars, "
             "0% = the original against other shortlist tracks.")
BANDS = ((30, 165), (165, 430), (430, 1150), (1150, 3000), (3000, 6000), (6000, 11000))
# A bar closer to the recording than the recording is to its own repeat cannot be a rebuild.
COPY_FACTOR = 0.5
# The measures that put every measurable pair of the ledger in the ear's order (2026-12-25), in
# both scopes. Their mean is the combined score. Change this only together with docs/research/score-calibration.md.
COMBINED = ("hits", "mod", "stereo", "cqt")

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE.parent / "calibration" / "pairs.json"
DEFAULT_SET = HERE.parent / "scratch" / "calibration-set"


# ---------------------------------------------------------------- features of one bar

@functools.lru_cache(maxsize=None)
def _mel(n_fft, n_mels):
    import librosa
    return librosa.filters.mel(sr=SR, n_fft=n_fft, n_mels=n_mels, fmin=30, fmax=11000)


def _stft_power(x, n_fft, hop):
    import librosa
    return np.abs(librosa.stft(x.astype(np.float32), n_fft=n_fft, hop_length=hop)) ** 2


def _logmel(x, n_fft=2048, hop=441, n_mels=80, floor=-50.0):
    return np.maximum(10 * np.log10(_mel(n_fft, n_mels) @ _stft_power(x, n_fft, hop) + 1e-7), floor)


def _band_power(x, n_fft=2048, hop=441):
    """Power per BANDS band and frame."""
    S = _stft_power(x, n_fft, hop)
    f = np.fft.rfftfreq(n_fft, 1 / SR)
    return np.array([S[(f >= lo) & (f < hi)].sum(0) for lo, hi in BANDS]) + 1e-9


def _cells(P, n):
    """Mean of P (bands x frames) over n equal time cells, in dB."""
    edges = np.linspace(0, P.shape[1], n + 1).astype(int)
    return 10 * np.log10(np.array([P[:, a:max(b, a + 1)].mean(1) for a, b in zip(edges[:-1], edges[1:])]).T)


def _cqt(x):
    import librosa
    return np.abs(librosa.cqt(x.astype(np.float32), sr=SR, hop_length=512, fmin=librosa.note_to_hz("C2"),
                              n_bins=84, bins_per_octave=12))


def _corr(a, b):
    a = a - a.mean()
    b = b - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d > 0 else 0.0


def _onset_env(x):
    """Onset strength every 2.9 ms in four frequency groups: the rise of the log-mel spectrum."""
    L = _logmel(x, n_fft=512, hop=128, n_mels=40, floor=-60.0)
    rise = np.maximum(0, np.diff(L, axis=1))
    return np.array([rise[a:b].sum(0) for a, b in ((0, 10), (10, 20), (20, 30), (30, 40))])


def _note_events(C, ref_max):
    """(pitch bin, frame) where a semitone band of the CQT rises by 6 dB to within 30 dB of the loudest."""
    D = 20 * np.log10(C + 1e-9) - 20 * np.log10(ref_max + 1e-9)
    rise = D[:, 2:] - D[:, :-2]
    hit = (rise > 6) & (D[:, 2:] > -30)
    hit[:, 1:] &= ~hit[:, :-1]  # the start of a rise only
    return [(int(b), int(t)) for b, t in zip(*np.nonzero(hit))]


def _band_hits(x, rise_db=6.0, within_db=25.0, gap=0.05):
    """Per band: the times (s) where the band's level rises by `rise_db` in 9 ms, at most one per `gap`."""
    S = _stft_power(x, 1024, 128)
    f = np.fft.rfftfreq(1024, 1 / SR)
    out = []
    for lo, hi in BANDS:
        L = 10 * np.log10(S[(f >= lo) & (f < hi)].sum(0) + 1e-9)
        rise = L[3:] - L[:-3]
        ok = (rise > rise_db) & (L[3:] > L.max() - within_db)
        times, last = [], -1.0
        for i in np.nonzero(ok)[0]:
            t = (i + 3) * 128 / SR
            if t - last >= gap:
                times.append(t)
            last = t
        out.append(times)
    return out


def hit_errors(ref, got, cap=0.08):
    """Timing error (s) of every hit in `ref` against the nearest in `got`; a hit with none within `cap` costs `cap`."""
    got = np.asarray(got)
    return [min(cap, float(np.abs(got - t).min())) if len(got) else cap for t in ref]


class Bar:
    """One bar of stereo audio, with the features the measures need, computed once."""

    def __init__(self, x):
        self.x = np.asarray(x, dtype=np.float64)
        self.m = self.x.mean(1)

    @functools.cached_property
    def logmel(self):
        return _logmel(self.m)

    @functools.cached_property
    def mel_power(self):
        return _mel(2048, 80) @ _stft_power(self.m, 2048, 441) + 1e-9

    @functools.cached_property
    def coarse(self):
        return _logmel(self.m, 4096, 1024)

    @functools.cached_property
    def fine(self):
        return _logmel(self.m, n_fft=256, hop=64, n_mels=16, floor=-60.0)

    @functools.cached_property
    def onset(self):
        return _onset_env(self.m)

    @functools.cached_property
    def band(self):
        return _band_power(self.m)

    @functools.cached_property
    def band_lr(self):
        return _band_power(self.x[:, 0]), _band_power(self.x[:, 1])

    @functools.cached_property
    def hits(self):
        return _band_hits(self.m)

    @functools.cached_property
    def cqt(self):
        return _cqt(self.m)


# ---------------------------------------------------------------- measures
# Each takes the original's bar and the render's bar and returns a distance: lower is closer.

def m_tone(o, r):
    """tone.py: mean absolute log-mel difference, 80 bands, 10 ms frames."""
    return float(np.abs(o.logmel - r.logmel).mean())


def m_ltspec(o, r):
    """Long-term spectrum: the bar's average level per mel band."""
    return float(np.abs(10 * np.log10(o.mel_power.mean(1)) - 10 * np.log10(r.mel_power.mean(1))).mean())


def m_excess(o, r):
    """Only what the render has too much of, per mel band and frame."""
    return float(np.maximum(0, r.logmel - o.logmel).mean())


def m_deficit(o, r):
    """Only what the render lacks, per mel band and frame."""
    return float(np.maximum(0, o.logmel - r.logmel).mean())


def m_onset(o, r):
    """Onset strength every 2.9 ms in four frequency groups: 1 - correlation."""
    return float(np.mean([1 - _corr(a, b) for a, b in zip(o.onset, r.onset)]))


def m_attack(o, r):
    """Log-mel difference at 1.5 ms steps in the 40 ms after each of the original's onsets."""
    env = o.onset.sum(0)
    thr = env.mean() + env.std()
    peaks = [i for i in range(1, len(env) - 1) if env[i] > thr and env[i] >= env[i - 1] and env[i] >= env[i + 1]]
    if not peaks:
        return float(np.abs(o.fine - r.fine).mean())
    n = min(o.fine.shape[1], r.fine.shape[1])
    mask = np.zeros(n, bool)
    for p in peaks:
        a = p * 2  # onset frames are 128 samples, fine frames 64
        mask[a:a + int(0.040 * SR / 64)] = True
    return float(np.abs(o.fine[:, :n] - r.fine[:, :n])[:, mask].mean())


def m_hits(o, r):
    """Hits per band: mean timing error in ms, both ways (a missing or extra hit costs 80 ms)."""
    err = []
    for a, b in zip(o.hits, r.hits):
        err += hit_errors(a, b) + hit_errors(b, a)
    return 1000 * float(np.mean(err)) if err else 0.0


def m_mrstft(o, r):
    """Log-mel difference at three time resolutions (1.5, 10 and 23 ms)."""
    coarse = np.abs(o.coarse - r.coarse).mean()
    return float(np.mean([np.abs(o.fine - r.fine).mean(), np.abs(o.logmel - r.logmel).mean(), coarse]))


def _cell_diff(o, r, n):
    return np.abs(_cells(o.band, n) - _cells(r.band, n))


def m_bandbar(o, r):
    """Level per band over the whole bar."""
    return float(_cell_diff(o, r, 1).mean())


def m_bandbar_max(o, r):
    """Level per band over the whole bar: the worst band."""
    return float(_cell_diff(o, r, 1).max())


def m_beat(o, r):
    """Level per band and beat."""
    return float(_cell_diff(o, r, 4).mean())


def m_step16(o, r):
    """Level per band and sixteenth."""
    return float(_cell_diff(o, r, 16).mean())


def _pct(P, q):
    return np.percentile(10 * np.log10(P), q, axis=1)


def m_gaps(o, r):
    """Level between hits: the 10th percentile of each band's level."""
    return float(np.abs(_pct(o.band, 10) - _pct(r.band, 10)).mean())


def m_peaks(o, r):
    """Level on hits: the 95th percentile of each band's level."""
    return float(np.abs(_pct(o.band, 95) - _pct(r.band, 95)).mean())


def m_dynamics(o, r):
    """Depth of each band's level: 95th minus 10th percentile."""
    return float(np.abs((_pct(o.band, 95) - _pct(o.band, 10)) - (_pct(r.band, 95) - _pct(r.band, 10))).mean())


def m_envcorr(o, r):
    """cmp.py: 1 - correlation of each band's envelope."""
    return float(np.mean([1 - _corr(np.sqrt(a), np.sqrt(b)) for a, b in zip(o.band, r.band)]))


def m_mod(o, r):
    """Modulation: the 1 to 20 Hz spectrum of each band's level curve (beating, tremolo, ring)."""
    out = []
    for a, b in zip(o.band, r.band):
        n = min(len(a), len(b))
        f = np.fft.rfftfreq(n, 441 / SR)
        keep = (f >= 1) & (f <= 20)
        A = np.abs(np.fft.rfft(10 * np.log10(a[:n]) * np.hanning(n)))[keep] / n
        B = np.abs(np.fft.rfft(10 * np.log10(b[:n]) * np.hanning(n)))[keep] / n
        out.append(np.abs(A - B).mean())
    return float(np.mean(out))


def m_stereo(o, r):
    """Left minus right level per band and beat."""
    def lr(bar):
        left, right = bar.band_lr
        return _cells(left, 4) - _cells(right, 4)
    return float(np.abs(lr(o) - lr(r)).mean())


def m_chroma(o, r):
    """cmp.py note match: 1 - correlation of pitch-class energy over time."""
    n = min(o.cqt.shape[1], r.cqt.shape[1])
    co = np.array([o.cqt[i::12, :n].sum(0) for i in range(12)])
    cr = np.array([r.cqt[i::12, :n].sum(0) for i in range(12)])
    return 1 - _corr(co.ravel(), cr.ravel())


def m_cqt(o, r):
    """cmp.py: 1 - cosine of the compressed semitone spectrum."""
    n = min(o.cqt.shape[1], r.cqt.shape[1])
    a = np.log1p(30 * o.cqt[:, :n]).ravel()
    b = np.log1p(30 * r.cqt[:, :n]).ravel()
    return float(1 - (a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-12))


def _events(o, r):
    ref = o.cqt.max()
    return _note_events(o.cqt, ref), _note_events(r.cqt, ref)


def m_notes(o, r):
    """Note starts per semitone: 1 - F-score of the render's starts against the original's (35 ms)."""
    eo, er = _events(o, r)
    if not eo and not er:
        return 0.0
    hit = lambda e, pool: sum(any(b == b2 and abs(t - t2) <= 3 for b2, t2 in pool) for b, t in e)
    rec = hit(eo, er) / max(len(eo), 1)
    prec = hit(er, eo) / max(len(er), 1)
    return 1 - (2 * prec * rec / (prec + rec) if prec + rec else 0.0)


def m_notecount(o, r):
    """Number of note starts against the original's: |log2 of the ratio|."""
    eo, er = _events(o, r)
    return float(abs(np.log2((len(er) + 1) / (len(eo) + 1))))


MEASURES = {
    "tone": m_tone, "ltspec": m_ltspec, "mrstft": m_mrstft, "excess": m_excess, "deficit": m_deficit,
    "onset": m_onset, "hits": m_hits, "attack": m_attack, "envcorr": m_envcorr, "mod": m_mod,
    "bandbar": m_bandbar, "bandbar_max": m_bandbar_max, "beat": m_beat, "step16": m_step16,
    "gaps": m_gaps, "peaks": m_peaks, "dynamics": m_dynamics, "stereo": m_stereo,
    "chroma": m_chroma, "cqt": m_cqt, "notes": m_notes, "notecount": m_notecount,
}


# ---------------------------------------------------------------- a track and its scale

def parse_bars(text):
    """'1-4,21-28' -> [1, 2, 3, 4, 21, ...]"""
    out = []
    for part in str(text).split(","):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition("-")
        out.extend(range(int(a), int(b or a) + 1))
    return sorted(set(out))


def bars_text(bars):
    """[1, 2, 3, 4, 21] -> '1-4,21'"""
    out, bars = [], sorted(bars)
    while bars:
        a = b = bars.pop(0)
        while bars and bars[0] == b + 1:
            b = bars.pop(0)
        out.append(str(a) if a == b else f"{a}-{b}")
    return ",".join(out) or "none"


def read_audio(path):
    import soundfile as sf
    x, sr = sf.read(str(path), always_2d=True)
    if sr != SR:
        raise SystemExit(f"{path}: {sr} Hz, expected {SR}")
    return x if x.shape[1] == 2 else np.repeat(x[:, :1], 2, axis=1)


class Track:
    """The original, cut into bars, and the scale of every measure on it."""

    def __init__(self, original, bar, nbars, repeats, others=(), measures=MEASURES):
        self.bar_len, self.nbars, self.measures = int(bar), int(nbars), dict(measures)
        self.gain = 0.1 / (np.sqrt((original.mean(1) ** 2).mean()) + 1e-12)
        self.original = original * self.gain
        self._bars = {}
        self.same, self.other = {}, {}
        pairs = [(a, b) for a, b in repeats]
        for name, fn in self.measures.items():
            self.same[name] = float(np.mean([fn(self.bar(a), self.bar(b)) for a, b in pairs]))
        strangers = []
        for o in others:
            o = o * (0.1 / (np.sqrt((o.mean(1) ** 2).mean()) + 1e-12))
            for a, _ in pairs:
                seg = self.cut(o, a)
                if seg is not None:
                    strangers.append((a, Bar(seg)))
        for name, fn in self.measures.items():
            self.other[name] = float(np.mean([fn(self.bar(a), s) for a, s in strangers])) if strangers else float("nan")

    def cut(self, x, bar, offset_bar=1):
        a = (bar - offset_bar) * self.bar_len
        if a < 0 or a + self.bar_len > len(x):
            return None
        return x[a:a + self.bar_len]

    def bar(self, n):
        if n not in self._bars:
            self._bars[n] = Bar(self.cut(self.original, n))
        return self._bars[n]

    def closeness(self, name, distance):
        """Distance -> percent. Higher is closer."""
        span = self.other[name] - self.same[name]
        return 100 * (self.other[name] - distance) / span if span > 0 else float("nan")


class Render:
    """A rebuild, per bar, against its track. `offset_bar` is the bar a clip starts on."""

    def __init__(self, track, audio, offset_bar=1, original_audio_bars=()):
        self.track, self.audio, self.offset = track, audio, offset_bar
        self.declared = set(original_audio_bars)
        self.have = [b for b in range(1, track.nbars + 1) if track.cut(audio, b, offset_bar) is not None]
        self._dist = {}

    def distances(self, bars):
        """{measure: {bar: distance}} with the render's level matched to the original over `bars`."""
        bars = tuple(sorted(bars))
        if bars not in self._dist:
            t = self.track
            segs = {b: t.cut(self.audio, b, self.offset) for b in bars}
            po = np.mean([(t.bar(b).m ** 2).mean() for b in bars])
            pr = np.mean([(segs[b].mean(1) ** 2).mean() for b in bars])
            g = np.sqrt(po / (pr + 1e-20))
            rb = {b: Bar(segs[b] * g) for b in bars}
            self._dist[bars] = {name: {b: fn(t.bar(b), rb[b]) for b in bars} for name, fn in t.measures.items()}
        return self._dist[bars]

    @functools.cache
    def copied_bars(self):
        """Bars closer to the recording than the recording's own repeat: they play the recording."""
        t = self.track
        g = self._gain_all()
        tone = {b: m_tone(t.bar(b), Bar(t.cut(self.audio, b, self.offset) * g)) for b in self.have}
        return frozenset(b for b, d in tone.items() if d < COPY_FACTOR * t.same_tone)

    @functools.cache
    def _gain_all(self):
        t = self.track
        po = np.mean([(t.bar(b).m ** 2).mean() for b in self.have])
        pr = np.mean([(t.cut(self.audio, b, self.offset).mean(1) ** 2).mean() for b in self.have])
        return np.sqrt(po / (pr + 1e-20))

    def rebuilt_bars(self):
        return [b for b in self.have if b not in self.declared and b not in self.copied_bars()]


def _same_tone(track):
    if "tone" in track.same:
        return track.same["tone"]
    return float("nan")


Track.same_tone = property(_same_tone)


def score_bars(render, bars, names=None):
    """{measure: closeness %} over `bars`. Higher is closer."""
    d = render.distances(bars)
    return {n: render.track.closeness(n, float(np.mean(list(d[n].values())))) for n in (names or d)}


def combined(scores, names=COMBINED):
    """The combined score: the mean of the measures that agreed with the ear. Higher is closer."""
    return float(np.mean([scores[n] for n in names]))


# ---------------------------------------------------------------- the ear's pairs

def judge(kind, worse, better, noise):
    """How a measure ranks one pair. `worse`, `better`: closeness %, `noise`: the measure's resolution in %.

    ordered pair: 'agrees' when the version the ear preferred is closer by more than the noise,
                  'tied' when the two are within the noise, 'disagrees' otherwise.
    same pair (the ear heard no difference): 'agrees' when they are within one point.
    """
    if not (np.isfinite(worse) and np.isfinite(better)):
        return "n/a"
    gap = better - worse
    if kind == "same":
        return "agrees" if abs(gap) <= 1.0 else "disagrees"
    if abs(gap) <= noise:
        return "tied"
    return "agrees" if gap > 0 else "disagrees"


def load_set(manifest_path, set_dir, measures=MEASURES):
    man = json.loads(Path(manifest_path).read_text())
    set_dir = Path(set_dir)
    tracks = {}
    for name, t in man["tracks"].items():
        others = [read_audio(set_dir / f) for f in t["others"]]
        tracks[name] = Track(read_audio(set_dir / t["original"]), t["bar"], t["bars"],
                             [tuple(p) for p in t["repeats"]], others, measures)
    renders = {}
    for name, v in man["versions"].items():
        renders[name] = Render(tracks[v["track"]], read_audio(set_dir / v["file"]), v.get("offset_bar", 1),
                               parse_bars(v.get("original_audio_bars", "")))
    return man, tracks, renders


def run_pairs(man, renders, noise=1.0):
    """For every pair and scope: closeness of both versions per measure, and the verdict."""
    rows = []
    for p in man["pairs"]:
        w, b = renders[p["worse"]], renders[p["better"]]
        common = [x for x in w.have if x in b.have]
        if p.get("bars"):
            common = [x for x in common if x in parse_bars(p["bars"])]
        rw, rb = set(w.rebuilt_bars()), set(b.rebuilt_bars())
        rebuilt = [x for x in common if x in rw and x in rb]
        for scope, bars in (("heard", common), ("rebuilt", rebuilt)):
            if not bars:
                continue
            sw, sb = score_bars(w, bars), score_bars(b, bars)
            rows.append(dict(pair=p["id"], kind=p["kind"], scope=scope, bars=bars_text(bars),
                             worse=p["worse"], better=p["better"],
                             measures={n: dict(worse=sw[n], better=sb[n], verdict=judge(p["kind"], sw[n], sb[n], noise))
                                       for n in sw}))
    return rows


def print_pairs(rows, out=None):
    w = (out or sys.stdout).write
    w(DIRECTION + "\n")
    w("Each cell: closeness of the version the ear liked less > the one it preferred, then the verdict.\n")
    names = list(rows[0]["measures"])
    for scope in ("heard", "rebuilt"):
        sel = [r for r in rows if r["scope"] == scope]
        w(f"\n## scope: {scope} bars ({'all bars the user heard' if scope == 'heard' else 'without bars that play the recording'})\n")
        for r in sel:
            w(f"  {r['pair']} [{r['kind']}] bars {r['bars']}: {r['worse']} vs {r['better']}\n")
        w("\n" + "measure".ljust(13) + "".join(r["pair"].ljust(26) for r in sel) + "result\n")
        for n in names:
            cells = []
            for r in sel:
                m = r["measures"][n]
                cells.append(f"{m['worse']:6.1f} > {m['better']:6.1f} {m['verdict']}".ljust(26))
            w(n.ljust(13) + "".join(cells) + grade([r["measures"][n] for r in sel], [r["kind"] for r in sel]) + "\n")


def grade(cells, kinds):
    """KEEP: agrees on every pair. weak: never against the ear and in the ear's order, but within the
    noise somewhere. drop: against the ear on a pair, or tied with the wrong order."""
    verdicts = [c["verdict"] for c in cells]
    if all(v == "agrees" for v in verdicts):
        return "KEEP"
    bad = sum(v == "disagrees" for v in verdicts)
    order = all(c["better"] > c["worse"] for c, k in zip(cells, kinds) if k == "ordered")
    if bad == 0 and order:
        return "weak"
    return f"drop ({bad} against the ear)" if bad else "drop (cannot tell a pair apart)"


def survivors(rows, grades=("KEEP", "weak")):
    """Measures that are in the ear's order on every pair, in the heard scope and the rebuilt scope."""
    names = list(rows[0]["measures"])
    return [n for n in names
            if grade([r["measures"][n] for r in rows], [r["kind"] for r in rows]) in grades]


# ---------------------------------------------------------------- command line

def cmd_pairs(args):
    man, _, renders = load_set(args.manifest, args.set)
    rows = run_pairs(man, renders, args.noise)
    for r in rows:
        r["measures"]["COMBINED"] = dict(
            worse=combined({n: m["worse"] for n, m in r["measures"].items()}),
            better=combined({n: m["better"] for n, m in r["measures"].items()}))
        c = r["measures"]["COMBINED"]
        c["verdict"] = judge(r["kind"], c["worse"], c["better"], args.noise)
    print_pairs(rows)
    keep = [n for n in survivors(rows) if n != "COMBINED"]
    print("\nin the ear's order on every pair, both scopes:", ", ".join(keep) or "none")
    print("combined score uses:", ", ".join(COMBINED), "(their mean)")
    if set(keep) != set(COMBINED):
        print("WARNING: the combined score no longer matches the measures that pass. Update COMBINED and the doc.")
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=1))
    return 0


def cmd_score(args):
    man = json.loads(Path(args.manifest).read_text())
    t = man["tracks"][args.track]
    set_dir = Path(args.set)
    names = MEASURES if args.all_measures else {n: MEASURES[n] for n in dict.fromkeys(COMBINED + ("tone",))}
    track = Track(read_audio(args.original or set_dir / t["original"]), t["bar"], t["bars"],
                  [tuple(p) for p in t["repeats"]], [read_audio(set_dir / f) for f in t["others"]], names)
    sections = {k: parse_bars(v) for k, v in t["sections"].items()}
    print(DIRECTION)
    print("combined = the mean of " + ", ".join(COMBINED) + ". 'tone' is the old tone.py measure, shown for "
          "reference only: it has ranked pairs against the ear.")
    for path in args.renders:
        r = Render(track, read_audio(path), args.offset_bar, parse_bars(args.original_audio_bars))
        copied = r.copied_bars() - r.declared
        rebuilt = r.rebuilt_bars()
        print(f"\n{Path(path).name}")
        print(f"  left out, declared to play the recording: bars {bars_text(r.declared)}")
        if copied:
            print(f"  left out, measured as a copy of the recording (closer than its own repeat): bars {bars_text(copied)}")
        if not rebuilt:
            print("  no rebuilt bars: nothing to score")
            continue
        cols = ["combined"] + list(names)
        print("  " + "bars".ljust(16) + "".join(c.rjust(10) for c in cols) + "   (higher = closer)")
        for label, bars in list(sections.items()) + [("REBUILT", rebuilt)]:
            use = [b for b in bars if b in rebuilt]
            if not use:
                print("  " + label.ljust(16) + "  plays the recording (by construction), not scored")
                continue
            sc = score_bars(r, use)
            tag = label if len(use) == len(bars) else f"{label} ({bars_text(use)})"
            print("  " + tag.ljust(16) + f"{combined(sc):9.1f}%" + "".join(f"{sc[n]:9.1f}%" for n in names))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pairs", "score"):
        p = sub.add_parser(name)
        p.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
        p.add_argument("--set", default=str(DEFAULT_SET), help="local folder with the originals and the heard versions")
    p = sub.choices["pairs"]
    p.add_argument("--noise", type=float, default=1.0, help="points within which two versions count as tied")
    p.add_argument("--json")
    p = sub.choices["score"]
    p.add_argument("--track", required=True)
    p.add_argument("--original", help="the original WAV (default: the one in the set)")
    p.add_argument("--original-audio-bars", required=True,
                   help="bars where the render plays the recording itself, e.g. 1-4,21-28, or 'none'")
    p.add_argument("--offset-bar", type=int, default=1, help="the bar a clip starts on")
    p.add_argument("--all-measures", action="store_true")
    p.add_argument("renders", nargs="+")
    args = ap.parse_args(argv)
    if args.cmd == "score" and args.original_audio_bars.strip().lower() == "none":
        args.original_audio_bars = ""
    return cmd_pairs(args) if args.cmd == "pairs" else cmd_score(args)


if __name__ == "__main__":
    sys.exit(main())
