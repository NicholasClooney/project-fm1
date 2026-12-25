"""Check one part of a rebuild against the original: pass or fail, with reasons.

    scratch/venv/bin/python -I tools/check_part.py check --track t1 --original-audio none [--part low-drum] <render.wav>
    scratch/venv/bin/python -I tools/check_part.py check --track t1 --original-audio 1-4,21-28 --original-audio drum=5-20 <mix.wav>
    scratch/venv/bin/python -I tools/check_part.py runs       [--only <id>] [--markdown]
    scratch/venv/bin/python -I tools/check_part.py calibrate

A part is a frequency band over a range of bars (calibration/parts.json). `check` prints, per part,
one row per check: missing and extra hits (each with its bar and step), hits that are too quiet,
late or early hits, notes cut short or ringing on, the level per section, the stereo placement,
the partials of the catalogued hit and the note count against the melody.

Both sides are measured on the ORIGINAL's scale: a hit that is there but more than 6 dB too
quiet is reported. Bars that play the recording are never checked: `--original-audio` is required and names
them, for the whole mix (`1-4,21-28`) or for one part or kind (`drum=5-20`).

`runs` checks every version listed in calibration/parts.json. `calibrate` prints the statistics the
limits were set from: the original against its own repeated bars, and each version the ear has
judged. The limits are a filter, not proof. See docs/research/part-check-results.md.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ear_score as es

SR = es.SR
HOP = 128  # 2.9 ms, as in ear_score._band_hits
GRID = (0.0, 0.30, 0.5, 0.80)  # where the four sixteenths of a beat fall: both tracks swing 60%

# The hit detector, taken unchanged from part 1 (ear_score._band_hits): not tuned on any version.
RISE_DB = 6.0      # a hit is a rise of this much ...
RISE_S = 0.009     # ... within this time (longer in a narrow band, see lag())
WITHIN_DB = 25.0   # ... to within this much of the loudest level of the ORIGINAL's band
SMOOTH = 1024     # samples the band's power is smoothed over (23 ms)
GAP_S = 0.05       # at most one hit per this time
MATCH_S = 0.08     # a hit with no partner within this time is missing or extra

# Limits, set from `calibrate` on 2026-12-25 (docs/research/part-check-results.md has the figures and
# the rule). hits, late and decay are counted ABOVE the part's own floor: what the original shows
# against its own repeated bars. Change them only together with that doc.
LIMITS = dict(
    hits=0.85,       # missing + extra + too quiet hits per bar of a section, above the floor
    late=0.5,        # late or early hits per bar, above the floor
    decay=0.3,       # share of the measured notes cut short or ringing on, above the floor
    level_db=2.7,    # level of the part's band in one section against the original
    stereo_db=4.6,   # left minus right of the band in one section against the original
    notes_ratio=3.5,  # note count over the melody's count
    partial_pct=3.0,  # partials of the catalogued hit. NOT from data: no rebuilt drum has been accepted yet
)
# What counts as one fault. Definitions, not tuned on any version.
QUIET_DB = 6.0    # a matched hit this far below the original's (the detector's own rise) is too quiet
LATE_MS = 30.0    # a matched hit this far from the original's is late or early
DECAY_DB = 10.0   # a note this much further down (or up) than the original's before the next hit
STRONG_DB = 6.0   # the partials of a hit within this much of its strongest are compared

HERE = Path(__file__).resolve().parent
DEFAULT_PARTS = HERE.parent / "calibration" / "parts.json"
DEFAULT_PAIRS = es.DEFAULT_MANIFEST
DEFAULT_SET = es.DEFAULT_SET


# ---------------------------------------------------------------- the grid

def step_time(bar_len, step):
    """Seconds from the bar line to sixteenth `step` (0..15) on the swung grid."""
    beat = bar_len / 4 / SR
    return (step // 4 + GRID[step % 4]) * beat


def place(t, bar_len, offset_bar=1):
    """(bar, step, ms after that step) of a time in seconds: the nearest sixteenth of the swung grid."""
    bar_s = bar_len / SR
    bar = int(t // bar_s)
    inside = t - bar * bar_s
    starts = [step_time(bar_len, s) for s in range(16)] + [bar_s]
    k = int(np.argmin([abs(inside - s) for s in starts]))
    if k == 16:
        bar, k, inside = bar + 1, 0, inside - bar_s
    return bar + offset_bar, k, int(round((inside - starts[k]) * 1000))


def where(t, bar_len, offset_bar=1):
    bar, step, ms = place(t, bar_len, offset_bar)
    return f"bar {bar} step {step + 1}" + (f" {ms:+d} ms" if abs(ms) >= 15 else "")


# ---------------------------------------------------------------- one band of one file

class Band:
    """One frequency band of a stereo file: its level curve and its power per bar."""

    def __init__(self, x, lo, hi):
        from scipy import signal
        self.lo, self.hi = lo, hi
        sos = signal.butter(4, [lo, min(hi, 0.49 * SR)], btype="band", fs=SR, output="sos")
        self.left = signal.sosfiltfilt(sos, x[:, 0])
        self.right = signal.sosfiltfilt(sos, x[:, 1])
        mono = 0.5 * (self.left + self.right)
        self.mono = mono
        n = len(mono)
        from scipy import fft
        power = np.abs(signal.hilbert(mono, fft.next_fast_len(n)))[:n] ** 2
        win = np.hanning(SMOOTH)  # the same 23 ms the detector of part 1 looked through
        power = signal.fftconvolve(power, win / win.sum(), mode="same")
        self.level = 10 * np.log10(np.maximum(power[::HOP], 0) + 1e-14)  # dB every 2.9 ms

    def lag(self):
        """Frames a rise is measured over: 9 ms, or one period of the band's width when that is longer."""
        return max(int(round(RISE_S * SR / HOP)), int(np.ceil(SR / HOP / max(self.hi - self.lo, 1.0))))

    def power(self, a, b, channel="mono"):
        seg = getattr(self, channel)[a:b]
        return float((seg ** 2).mean()) + 1e-14 if len(seg) else 1e-14


def find_hits(level, lag, ceiling, rise_db=RISE_DB, within_db=WITHIN_DB):
    """[(time s, peak level dB)] of the hits of a level curve: a rise of `rise_db` within `lag` frames to
    within `within_db` of `ceiling`, at most one per GAP_S. The peak is the loudest level in the 60 ms after."""
    rise = level[lag:] - level[:-lag]
    ok = (rise > rise_db) & (level[lag:] > ceiling - within_db)
    out, last = [], -1.0
    tail = int(0.06 * SR / HOP)
    for i in np.nonzero(ok)[0]:
        f = i + lag
        t = f * HOP / SR
        if t - last >= GAP_S:
            out.append((t, float(level[f:f + tail].max())))
        last = t
    return out


def nearest(t, hits, cap=MATCH_S):
    """The hit of `hits` closest to time t, or None when none lies within `cap`."""
    if not hits:
        return None
    k = int(np.argmin([abs(h[0] - t) for h in hits]))
    return hits[k] if abs(hits[k][0] - t) <= cap else None


def peak_near(level, t):
    """The loudest level from 20 ms before to 60 ms after time t."""
    f = int(round(t * SR / HOP))
    seg = level[max(f - int(0.02 * SR / HOP), 0):f + int(0.06 * SR / HOP)]
    return float(seg.max()) if len(seg) else -200.0


def decay_drop(level, t, t_end):
    """How far the level has fallen from the hit's peak by `t_end` (mean of the 20 ms before it), in dB."""
    f = int(round(t * SR / HOP))
    e = int(round(t_end * SR / HOP))
    w = max(2, int(0.02 * SR / HOP))
    if f < 0 or e - w <= f or e > len(level):
        return None
    return float(level[f:f + int(0.06 * SR / HOP)].max() - level[e - w:e].mean())


def partials(x, lo, hi, n=3, within_db=20.0):
    """The `n` strongest spectral peaks of mono x between lo and hi Hz: [(Hz, dB below the strongest)]."""
    size = 1 << int(np.ceil(np.log2(max(len(x) * 4, 8192))))
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), size))
    f = np.fft.rfftfreq(size, 1 / SR)
    keep = (f >= lo) & (f <= hi)
    s, f = spec[keep], f[keep]
    if len(s) < 3 or s.max() <= 0:
        return []
    db = 20 * np.log10(s / s.max() + 1e-12)
    peaks = [i for i in range(1, len(s) - 1) if s[i] >= s[i - 1] and s[i] > s[i + 1] and db[i] > -within_db]
    out = []
    for i in sorted(peaks, key=lambda i: -s[i]):
        if all(abs(f[i] / g - 1) > 0.04 for g, _ in out):  # one peak per 4% (less than a semitone)
            out.append((float(f[i]), float(db[i])))
        if len(out) == n:
            break
    return out


# ---------------------------------------------------------------- the checks

class Row:
    """One check of one part. status: PASS, FAIL, or SKIP (not checked, with the reason)."""

    def __init__(self, check, status, text, reasons=(), value=None):
        self.check, self.status, self.text, self.reasons, self.value = check, status, text, list(reasons), value


def check_hits(orig, rend, bars, bar_len, sections, offset_bar=1, limits=LIMITS, floor=None):
    """Rows 'hits', 'timing' and 'decay' of one band over `bars` (1-based, of the track).
    `orig` and `rend` are Bands of the whole original and of the render (which starts on `offset_bar`).
    sections: [(label, bars)] the hits are judged in. floor: {'hits', 'timing', 'decay'} of the
    original against its own repeated bars, taken off before a limit applies.

    A clear hit (RISE_DB, WITHIN_DB) of one side is matched by any faint hit of the other (half the
    rise, 6 dB further down), so a hit that sits on the detector's edge is not reported."""
    floor = floor or {}
    bar_s = bar_len / SR
    shift = (offset_bar - 1) * bar_s  # the render's time 0 in the original's time
    lag = orig.lag()
    fb = bar_len / HOP
    ceiling = max(float(orig.level[int((b - 1) * fb):int(b * fb)].max()) for b in bars)
    rlevel = rend.level
    so = find_hits(orig.level, lag, ceiling)
    wo = so + find_hits(orig.level, lag, ceiling, RISE_DB / 2, WITHIN_DB + 6)
    sr = [(t + shift, p) for t, p in find_hits(rlevel, lag, ceiling)]
    wr = sr + [(t + shift, p) for t, p in find_hits(rlevel, lag, ceiling, RISE_DB / 2, WITHIN_DB + 6)]
    bar_of = lambda t: int(t // bar_s) + 1
    so_in, sr_in = [h for h in so if bar_of(h[0]) in bars], [h for h in sr if bar_of(h[0]) in bars]
    missing, extra, quiet, late, cut, ring, measured = [], [], [], [], [], [], 0
    sixteenth = bar_s / 16
    every = sorted([t for t, _ in so] + [t for t, _ in sr])
    for to, po in so_in:
        partner = nearest(to, wr)
        if partner is None:
            missing.append((to, po))
            continue
        tr = partner[0]
        short = po - peak_near(rlevel, to - shift)
        if short > QUIET_DB:
            quiet.append((to, short))
            continue
        if abs(tr - to) * 1000 > LATE_MS:
            late.append((to, (tr - to) * 1000))
        nxt = min([t for t in every if t > max(to, tr) + GAP_S] + [to + 4 * sixteenth])
        if nxt - to < 1.5 * sixteenth:
            continue
        do = decay_drop(orig.level, to, nxt - 0.02)
        dr = decay_drop(rlevel, tr - shift, nxt - 0.02 - shift)
        if do is None or dr is None:
            continue
        measured += 1
        if dr - do > DECAY_DB:
            cut.append((to, dr - do))
        elif do - dr > DECAY_DB:
            ring.append((to, do - dr))
    for tr, pr in sr_in:
        if nearest(tr, wo) is None:
            extra.append((tr, pr))
    nb = len(bars)
    w = lambda t: where(t, bar_len)
    faults = sorted([(t, f"missing: {w(t)}") for t, _ in missing] + [(t, f"extra: {w(t)}") for t, _ in extra]
                    + [(t, f"too quiet by {d:.0f} dB: {w(t)}") for t, d in quiet])
    base = floor.get("hits", 0.0)
    per, bad = [], []
    for label, sb in sections:
        n = sum(bar_of(t) in sb for t, _ in faults)
        per.append((label, n / len(sb)))
        if n / len(sb) - base > limits["hits"]:
            bad.append(label)
    worst = max(per, key=lambda v: v[1])
    rows = [Row("hits", "FAIL" if bad else "PASS",
                f"{len(so_in)} in the original, {len(sr_in)} in the rebuild: {len(missing)} missing, {len(extra)} extra, "
                f"{len(quiet)} too quiet; worst section bars {worst[0]} with {worst[1]:.2f} per bar "
                f"(limit {limits['hits']} above the original's own {base:.2f})",
                [f"bars {label}: {r:.2f} per bar" + (" FAIL" if label in bad else "") for label, r in per]
                + [text for _, text in faults], worst[1] - base)]
    rows[0].detail = dict(missing=missing, extra=extra, quiet=quiet, sections=per)
    base = floor.get("timing", 0.0)
    rate = len(late) / nb
    rows.append(Row("timing", "FAIL" if rate - base > limits["late"] else "PASS",
                    f"{len(late)} hits more than {LATE_MS:.0f} ms off: {rate:.2f} per bar "
                    f"(limit {limits['late']} above the original's own {base:.2f})",
                    [f"{'late' if d > 0 else 'early'} by {abs(d):.0f} ms: {w(t)}" for t, d in late], rate - base))
    if measured < 4:
        rows.append(Row("decay", "SKIP", f"only {measured} notes with room to ring before the next hit"))
    else:
        base = floor.get("decay", 0.0)
        share = (len(cut) + len(ring)) / measured
        rows.append(Row("decay", "FAIL" if share - base > limits["decay"] else "PASS",
                        f"{len(cut)} notes cut short, {len(ring)} ringing on, of {measured} with room to ring: {share:.2f} "
                        f"(limit {limits['decay']} above the original's own {base:.2f})",
                        [f"cut short, {d:.0f} dB further down than the original before the next hit: {w(t)}" for t, d in cut]
                        + [f"rings on, {d:.0f} dB above the original before the next hit: {w(t)}" for t, d in ring], share - base))
    return rows


def check_levels(orig, rend, sections, bar_len, offset_bar=1, limits=LIMITS):
    """Rows 'level' and 'stereo': the band's level and its left minus right, per section, against the original."""
    gaps, pans = [], []
    for label, bars in sections:
        def power(band, channel, off):
            return np.mean([band.power((b - off) * bar_len, (b - off + 1) * bar_len, channel) for b in bars])
        gap = 10 * np.log10(power(rend, "mono", offset_bar) / power(orig, "mono", 1))
        lr = lambda band, off: 10 * np.log10(power(band, "left", off) / power(band, "right", off))
        gaps.append((label, float(gap)))
        pans.append((label, float(lr(rend, offset_bar) - lr(orig, 1))))
    rows = []
    for name, vals, limit, unit in (("level", gaps, limits["level_db"], "louder"), ("stereo", pans, limits["stereo_db"], "further left")):
        worst = max(vals, key=lambda v: abs(v[1]))
        bad = [f"bars {label}: {abs(v):.1f} dB {unit if v > 0 else {'louder': 'quieter', 'further left': 'further right'}[unit]} than the original"
               for label, v in vals if abs(v) > limit]
        rows.append(Row(name, "FAIL" if bad else "PASS",
                        f"worst section {worst[1]:+.1f} dB in bars {worst[0]} (limit {limit} dB)", bad, abs(worst[1])))
    return rows


def check_partials(orig_x, rend_x, catalogue, band, bar_len, checkable, offset_bar=1, limits=LIMITS):
    """Row 'partials': the strongest partials of each catalogued hit, original against rebuild at the same place."""
    if not catalogue:
        return Row("partials", "SKIP", "no catalogued hit for this part")
    reasons, worst, done = [], 0.0, 0
    for c in catalogue:
        if c["bar"] not in checkable:
            continue
        lo, hi = c.get("lo", band[0]), c.get("hi", band[1])
        n = int(c["len"] * SR)
        a = (c["bar"] - 1) * bar_len + int(step_time(bar_len, c["step"]) * SR)
        ra = a - (offset_bar - 1) * bar_len
        if ra < 0 or ra + n > len(rend_x) or a + n > len(orig_x):
            continue
        po = partials(orig_x[a:a + n], lo, hi, n=6)
        pr = partials(rend_x[ra:ra + n], lo, hi, n=6)
        if not po:
            continue
        done += 1
        tag = f"{c['sound']} (bar {c['bar']} step {c['step'] + 1})"
        if not pr:
            reasons.append(f"{tag}: nothing in the band")
            worst = 100.0
            continue
        strong = lambda ps: [f for f, d in ps if d > -STRONG_DB]
        err = max([min(100 * abs(g / f - 1) for g, _ in pr) for f in strong(po)]
                  + [min(100 * abs(g / f - 1) for g, _ in po) for f in strong(pr)])
        worst = max(worst, err)
        if err > limits["partial_pct"]:
            strongest = lambda ps: ", ".join(f"{f:.0f}" for f, d in ps if d > -STRONG_DB)
            reasons.append(f"{tag}: {err:.0f}% off. Strongest partials of the original {strongest(po)} Hz, "
                           f"of the rebuild {strongest(pr)} Hz")
    if not done:
        return Row("partials", "SKIP", "the catalogued hits lie in bars that play the recording")
    return Row("partials", "FAIL" if reasons else "PASS",
               f"{done} catalogued hits, worst partial {worst:.1f}% off (limit {limits['partial_pct']:.0f}%, provisional)", reasons, worst)


def check_note_count(part, count, limits=LIMITS):
    """Row 'notes': the rebuild's note count for this part against the melody's."""
    melody = part.get("melody_notes")
    if not melody:
        return Row("notes", "SKIP", "no melody count for this part")
    if count is None:
        return Row("notes", "SKIP", f"the melody has {melody} notes; pass --note-count {part['name']}=N to check")
    ratio = count / melody
    if count < melody:
        return Row("notes", "FAIL", f"{count} notes for a melody of {melody}", [f"{melody - count} notes of the melody are missing"], ratio)
    bad = ratio > limits["notes_ratio"]
    return Row("notes", "FAIL" if bad else "PASS", f"{count} notes for a melody of {melody} (limit {limits['notes_ratio']} times)",
               [f"{count} notes where the melody has {melody}: fitted neighbours, not a note list"] if bad else [], ratio)


# ---------------------------------------------------------------- a render against its track

def load_parts(path=DEFAULT_PARTS):
    man = json.loads(Path(path).read_text())
    for t in man["tracks"].values():
        for name, p in t["parts"].items():
            p["name"] = name
    return man


def parse_original_audio(items):
    """['1-4,21-28', 'drum=5-20'] -> {'all': [1..4, 21..28], 'drum': [5..20]}. 'none' means no bar."""
    if isinstance(items, dict):
        return {k: es.parse_bars(v) for k, v in items.items()}
    out = {}
    for item in items:
        key, eq, bars = item.partition("=")
        key, bars = (key, bars) if eq else ("all", key)
        out[key.strip()] = [] if bars.strip().lower() == "none" else es.parse_bars(bars)
    return out


class Checker:
    """The original of one track and the parts defined on it. Bands are filtered once and kept."""

    def __init__(self, original, track, parts):
        self.bar_len, self.nbars = int(track["bar"]), int(track["bars"])
        self.sections = [(k, es.parse_bars(v)) for k, v in track["sections"].items()]
        self.parts = parts
        self.original = original
        self.repeats = [tuple(p) for p in track.get("repeats", [])]
        self._bands, self._floor = {}, None

    def floor(self):
        """{part: {'hits', 'timing', 'decay'}}: what each check shows for the original against its own
        repeated bars (every bar "rebuilt" by the bar it repeats). No rebuild can be expected below it."""
        if self._floor is None:
            self._floor = {}
            twin = dict(self.repeats + [(b, a) for a, b in self.repeats])
            if twin:
                fake, n = np.zeros_like(self.original), self.bar_len
                for b, src in twin.items():
                    fake[(b - 1) * n:b * n] = self.original[(src - 1) * n:src * n]
                others = [b for b in range(1, self.nbars + 1) if b not in twin]
                self._floor = {}  # set before the call below, which asks for it
                res = self.check(fake, {"all": others}, floors=False)
                for name, r in res.items():
                    vals = {x.check: x for x in r["rows"]}
                    if vals:
                        d = vals["hits"].detail
                        nb = len(r["bars"])
                        self._floor[name] = dict(
                            hits=(len(d["missing"]) + len(d["extra"]) + len(d["quiet"])) / nb,
                            timing=vals["timing"].value or 0.0, decay=vals["decay"].value or 0.0)
        return self._floor

    def band(self, lo, hi):
        if (lo, hi) not in self._bands:
            self._bands[lo, hi] = Band(self.original, lo, hi)
        return self._bands[lo, hi]

    def check(self, audio, original_audio, parts=None, stem=False, note_counts=None, offset_bar=1, limits=LIMITS, floors=True):
        """{part: dict(bars=[...], rows=[Row], left_out=[...])} for a render.
        original_audio: {'all' | kind | part name: [bars that play the recording]}.
        stem: the file holds one layer alone, at the level it has in the mix; only parts with
        `solo_bars` are checked, and only there (elsewhere the original's band holds other instruments too)."""
        note_counts = note_counts or {}
        floor = self.floor() if floors else {}
        have = [b for b in range(1, self.nbars + 1)
                if 0 <= (b - offset_bar) * self.bar_len and (b - offset_bar + 1) * self.bar_len <= len(audio)]
        gain = 1.0
        if not stem:  # match the mix's level to the original over the bars that are rebuilt at all
            use = [b for b in have if b not in original_audio.get("all", [])] or have
            po = np.mean([(self.original[(b - 1) * self.bar_len:b * self.bar_len].mean(1) ** 2).mean() for b in use])
            pr = np.mean([(audio[(b - offset_bar) * self.bar_len:(b - offset_bar + 1) * self.bar_len].mean(1) ** 2).mean() for b in use])
            gain = float(np.sqrt(po / (pr + 1e-20)))
        audio = audio * gain
        out = {}
        for name in parts or list(self.parts):
            p = self.parts[name]
            if stem and not p.get("solo_bars"):
                continue
            lo, hi = p["band"]
            recorded = set(original_audio.get("all", [])) | set(original_audio.get(p["kind"], [])) | set(original_audio.get(name, []))
            wanted = es.parse_bars(p["solo_bars"] if stem and p.get("solo_bars") else p["bars"])
            bars = [b for b in wanted if b in have and b not in recorded]
            left_out = [b for b in wanted if b in have and b in recorded]
            if not bars:
                out[name] = dict(bars=[], left_out=left_out, rows=[])
                continue
            ob, rb = self.band(lo, hi), Band(audio, lo, hi)
            sections = [(es.bars_text(use), use) for use in ([b for b in sb if b in bars] for _, sb in self.sections) if use]
            rows = check_hits(ob, rb, bars, self.bar_len, sections, offset_bar, limits, floor.get(name))
            rows += check_levels(ob, rb, sections, self.bar_len, offset_bar, limits)
            rows.append(check_partials(self.original.mean(1), audio.mean(1), p.get("catalogue"), (lo, hi),
                                       self.bar_len, set(bars), offset_bar, limits))
            rows.append(check_note_count(p, note_counts.get(name), limits))
            out[name] = dict(bars=bars, left_out=left_out, rows=rows)
        return out


def verdict(result):
    """'PASS', 'FAIL' or 'recording' (nothing rebuilt to check) for one part's result."""
    if not result["rows"]:
        return "recording"
    return "FAIL" if any(r.status == "FAIL" for r in result["rows"]) else "PASS"


def print_result(name, part, result, out=None, max_reasons=12):
    w = (out or sys.stdout).write
    v = verdict(result)
    if v == "recording":
        w(f"\n{name} ({part['label']}, {part['band'][0]}-{part['band'][1]} Hz): plays the recording (by construction), not checked\n")
        return
    w(f"\n{name} ({part['label']}, {part['band'][0]}-{part['band'][1]} Hz), bars {es.bars_text(result['bars'])}: {v}\n")
    if result["left_out"]:
        w(f"  left out, plays the recording: bars {es.bars_text(result['left_out'])}\n")
    for r in result["rows"]:
        w(f"  {r.status:4s} {r.check:9s} {r.text}\n")
        for reason in r.reasons[:max_reasons]:
            w(f"         - {reason}\n")
        if len(r.reasons) > max_reasons:
            w(f"         - and {len(r.reasons) - max_reasons} more (--all-reasons)\n")


# ---------------------------------------------------------------- command line

def _checker(parts_man, pairs_man, set_dir, track, original=None):
    t = pairs_man["tracks"][track]
    return Checker(es.read_audio(original or Path(set_dir) / t["original"]), t, parts_man["tracks"][track]["parts"])


def cmd_check(args):
    parts_man, pairs_man = load_parts(args.parts), json.loads(Path(args.pairs).read_text())
    ck = _checker(parts_man, pairs_man, args.set, args.track, args.original)
    original_audio = parse_original_audio(args.original_audio)
    counts = {k: int(v) for k, v in (item.split("=") for item in args.note_count)}
    print("Each part is checked on the original's scale. Bars that play the recording are left out. PASS is a filter, not proof.")
    failed = 0
    for path in args.renders:
        print(f"\n# {Path(path).name}" + (" (the part alone)" if args.stem else ""))
        res = ck.check(es.read_audio(path), original_audio, args.part or None, args.stem, counts, args.offset_bar)
        for name, r in res.items():
            print_result(name, ck.parts[name], r, max_reasons=10 ** 6 if args.all_reasons else 12)
            failed += verdict(r) == "FAIL"
    return 1 if failed else 0


def run_all(parts_man, pairs_man, set_dir, only=None):
    """[(run, checker, {part: result})] for the runs of the manifest."""
    checkers, out = {}, []
    for run in parts_man["runs"]:
        if only and run["id"] not in only:
            continue
        path = Path(run["file"]).expanduser() if run["file"].startswith(("~", "/")) else Path(set_dir) / run["file"]
        if not path.exists():
            print(f"skipped {run['id']}: {path} is not here", file=sys.stderr)
            continue
        t = run["track"]
        if t not in checkers:
            checkers[t] = _checker(parts_man, pairs_man, set_dir, t)
        res = checkers[t].check(es.read_audio(path), parse_original_audio(run.get("original_audio", {})), run.get("parts"),
                                run.get("stem", False), run.get("note_count"), run.get("offset_bar", 1))
        out.append((run, checkers[t], res))
    return out


def cmd_runs(args):
    parts_man, pairs_man = load_parts(args.parts), json.loads(Path(args.pairs).read_text())
    done = run_all(parts_man, pairs_man, args.set, args.only)
    if args.markdown:
        print("| Version | Ear | Parts that pass | Parts that fail (failed checks) |")
        print("|---|---|---|---|")
        for run, ck, res in done:
            ok = [n for n, r in res.items() if verdict(r) == "PASS"]
            bad = [f"{n} ({', '.join(x.check for x in r['rows'] if x.status == 'FAIL')})"
                   for n, r in res.items() if verdict(r) == "FAIL"]
            print(f"| {run['id']} | {run.get('ear', '')} | {', '.join(ok) or 'none'} | {'; '.join(bad) or 'none'} |")
        return 0
    for run, ck, res in done:
        print(f"\n# {run['id']}: {run.get('ear', '')}")
        for name, r in res.items():
            print_result(name, ck.parts[name], r, max_reasons=10 ** 6 if args.all_reasons else 6)
    return 0


def cmd_calibrate(args):
    """The value of every check: the original against its own repeats, then every run of the manifest."""
    parts_man, pairs_man = load_parts(args.parts), json.loads(Path(args.pairs).read_text())
    checks = ("hits", "timing", "decay", "level", "stereo", "partials", "notes")
    head = "version".ljust(26) + "part".ljust(14) + "bars".ljust(14) + "".join(c.rjust(9) for c in checks)
    print("Value of each check. hits: worst section, per bar; timing: per bar; decay: share of notes; all three above the\n"
          "part's own floor. level, stereo: worst section in dB; partials: worst %; notes: count over the melody's.\n"
          "'own repeat' is the floor: the original against its own repeated bars.")
    print(head)
    fmt = lambda rows: "".join((f"{r.value:9.2f}" if r.value is not None else "        -") for r in rows)
    for track, t in pairs_man["tracks"].items():
        if track not in parts_man["tracks"]:
            continue
        ck = _checker(parts_man, pairs_man, args.set, track)
        for name, f in ck.floor().items():
            print("own repeat".ljust(26) + name.ljust(14) + "".ljust(14) + f"{f['hits']:9.2f}{f['timing']:9.2f}{f['decay']:9.2f}")
    for run, ck, res in run_all(parts_man, pairs_man, args.set):
        for name, r in res.items():
            if r["rows"]:
                print(run["id"].ljust(26) + name.ljust(14) + es.bars_text(r["bars"]).ljust(14) + fmt(r["rows"]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "runs", "calibrate"):
        p = sub.add_parser(name)
        p.add_argument("--parts", default=str(DEFAULT_PARTS), help="the parts of each track and the versions to run")
        p.add_argument("--pairs", default=str(DEFAULT_PAIRS), help="bar length, sections and original of each track")
        p.add_argument("--set", default=str(DEFAULT_SET), help="local folder with the originals and the heard versions")
        p.add_argument("--all-reasons", action="store_true", help="print every hit, not the first few")
    p = sub.choices["check"]
    p.add_argument("--track", required=True)
    p.add_argument("--part", action="append", help="a part of the track (default: all of them); may be repeated")
    p.add_argument("--original", help="the original WAV (default: the one in the set)")
    p.add_argument("--original-audio", action="append", required=True,
                   help="bars where the render plays the recording: '1-4,21-28', 'drum=5-20', '<part>=5-8' or 'none'; may be repeated")
    p.add_argument("--stem", action="store_true", help="the file holds the part alone, at its level in the mix")
    p.add_argument("--note-count", action="append", default=[], help="<part>=N: the notes the rebuild plays in that part")
    p.add_argument("--offset-bar", type=int, default=1, help="the bar a clip starts on")
    p.add_argument("renders", nargs="+")
    p = sub.choices["runs"]
    p.add_argument("--only", action="append", help="a run id; may be repeated")
    p.add_argument("--markdown", action="store_true", help="one table row per part")
    args = ap.parse_args(argv)
    return {"check": cmd_check, "runs": cmd_runs, "calibrate": cmd_calibrate}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
