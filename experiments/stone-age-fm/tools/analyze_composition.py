"""Musical analysis of transcribed StoneAge stems: layers, harmony, motifs, form.

Usage: python tools/analyze_composition.py TRANSCRIPTS_DIR TRACK BPM LOOP_START TONIC_PC MODE
Input is the per-stem JSON from tools/transcribe_stems.py (or part A transcripts
with the same [start, end, pitch, amp] and [time, kind, strength] shapes).
Output is abstract statistics only: no ordered note lists leave this script
beyond short, repeated cells.
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

SCALES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10]}
DEGREE = {v: i + 1 for i, v in enumerate(SCALES["major"])}


def load(directory, track):
    d = Path(directory) / track
    return {k: json.loads((d / f"{k}.json").read_text()) for k in ("bass", "other", "vocals", "drums")}


def to_bars(notes, bpm, start):
    """Convert [s,e,p,a] into (bar, sixteenth slot, dur_beats, pitch) after the loop start."""
    beat = 60 / bpm
    out = []
    for s, e, p, a in notes:
        if s < start - 0.05:
            continue
        pos = (s - start) / beat * 4  # sixteenths
        slot = int(round(pos))
        out.append((slot // 16, slot % 16, (e - s) / beat, p))
    return out


def degree(p, tonic, mode):
    """Scale degree name, with b prefix for chromatic notes relative to the mode."""
    st = (p - tonic) % 12
    scale = SCALES[mode]
    if st in scale:
        return str(scale.index(st) + 1)
    return "c%d" % st


def mask(slots):
    return "".join("x" if i in slots else "." for i in range(16))


def top(counter, n=5, minimum=2):
    return [[k, v] for k, v in counter.most_common(n) if v >= minimum]


def bar_chroma(notes, nbars, bpm, start):
    beat = 60 / bpm
    ch = np.zeros((nbars, 12))
    for s, e, p, a in notes:
        for b in range(nbars):
            lo, hi = start + b * 4 * beat, start + (b + 1) * 4 * beat
            ov = min(e, hi) - max(s, lo)
            if ov > 0:
                ch[b, p % 12] += ov * (a + 0.2)
    return ch


def loop_period(chroma):
    n = len(chroma)
    unit = chroma / (np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9)
    sim = unit @ unit.T
    best = []
    for period in range(2, n // 2 + 1):
        vals = [sim[i, i + period] for i in range(n - period)]
        best.append((period, float(np.mean(vals))))
    return sim, sorted(best, key=lambda x: -x[1])[:4]


def sections(sim, win=2):
    """Boundaries where the bars before differ most from the bars after."""
    n = len(sim)
    score = []
    for i in range(win, n - win + 1):
        within = (sim[i - win:i, i - win:i].mean() + sim[i:i + win, i:i + win].mean()) / 2
        across = sim[i - win:i, i:i + win].mean()
        score.append((i, round(float(within - across), 3)))
    peaks = [i for k, (i, s) in enumerate(score) if s > 0.12 and
             all(s >= t for _, t in score[max(0, k - 2):k + 3])]
    return peaks


def analyze(directory, track, bpm, start, tonic, mode):
    stems = load(directory, track)
    beat = 60 / bpm
    dur = max(max(n[1] for n in stems["other"]), max(n[1] for n in stems["bass"]))
    nbars = int((dur - start) / (4 * beat))
    res = {"track": track, "bpm": bpm, "mode": f"{tonic} {mode}", "bars": nbars}

    # Layer roles
    layers = {}
    for name in ("bass", "other", "vocals"):
        ev = to_bars(stems[name], bpm, start)
        if not ev:
            continue
        pitches = [e[3] for e in ev]
        per_bar = Counter(e[0] for e in ev)
        layers[name] = {
            "notes_per_bar_mean": round(len(ev) / nbars, 2),
            "pitch_p10_p50_p90": np.percentile(pitches, [10, 50, 90]).round(0).tolist(),
            "dur_beats_p50": round(float(np.median([e[2] for e in ev])), 2),
            "degree_share": {k: round(v / len(ev), 2) for k, v in
                             Counter(degree(p, tonic, mode) for p in pitches).most_common(7)},
            "offbeat_share": round(sum(1 for e in ev if e[1] % 4 != 0) / len(ev), 2),
            "silent_bar_share": round(1 - len(per_bar) / nbars, 2),
        }
    res["layers"] = layers

    # Bass: per-bar onset mask + degree contour + weighted root per half bar
    bev = [e for e in to_bars(stems["bass"], bpm, start) if e[3] < 55]
    masks, contours, roots, half = Counter(), Counter(), [], []
    for b in range(nbars):
        bar = sorted((e for e in bev if e[0] == b), key=lambda e: e[1])
        if not bar:
            roots.append(None)
            half += [None, None]
            continue
        masks[mask({e[1] for e in bar})] += 1
        contours[" ".join(degree(e[3], tonic, mode) for e in bar[:8])] += 1
        for sel, store in ((bar, roots),) + tuple(([e for e in bar if (e[1] < 8) == (h == 0)], half) for h in (0, 1)):
            w = Counter()
            for e in sel:
                if e[1] != 15:  # skip pickups into the next bar
                    w[e[3] % 12] += min(e[2], 2.0)
            store.append((w.most_common(1)[0][0] - tonic) % 12 if w else None)
    res["bass"] = {"bar_masks": top(masks), "bar_degree_contours": top(contours, 5, 2)}
    res["harmony_half_bar_roots"] = [r if r is not None else -1 for r in half]

    # Harmonic rhythm and progressions (bass root per bar, tonic-relative semitones)
    clean = [r for r in roots]
    changes = sum(1 for a, b in zip(clean, clean[1:]) if a != b and a is not None and b is not None)
    res["harmony"] = {
        "bar_roots_semitones": [r if r is not None else -1 for r in clean],
        "root_changes_per_bar": round(changes / max(1, nbars - 1), 2),
        "root_share": {str(k): round(v / len(clean), 2) for k, v in
                       Counter(r for r in clean if r is not None).most_common(6)},
    }
    trig = Counter()
    for n in (3, 4):
        for i in range(len(clean) - n + 1):
            w = clean[i:i + n]
            if None not in w:
                trig[" ".join(map(str, w))] += 1
    res["harmony"]["progression_ngrams"] = top(trig, 8, 2)

    # Lead: highest note at each onset slot among other+vocals above MIDI 55
    up = to_bars(stems["other"] + stems["vocals"], bpm, start)
    lead = {}
    for b, s, d, p in up:
        if p >= 55 and (b, s) not in lead or ((b, s) in lead and p > lead[(b, s)][1]):
            lead[(b, s)] = (d, p)
    seq = sorted(lead.items())
    cells = Counter()
    for n in (3, 4, 5):
        for i in range(len(seq) - n):
            ps = [x[1][1] for x in seq[i:i + n + 1]]
            gap = (seq[i + n][0][0] * 16 + seq[i + n][0][1]) - (seq[i][0][0] * 16 + seq[i][0][1])
            if gap > 4 * n:
                continue
            cells[" ".join(f"{b - a:+d}" for a, b in zip(ps, ps[1:]))] += 1
    res["lead"] = {"onset_masks": top(Counter(mask({s for (b2, s) in lead if b2 == b}) for b in range(nbars)), 5, 2),
                   "interval_cells": top(cells, 10, 3),
                   "notes_per_bar_mean": round(len(lead) / nbars, 2)}

    # Motif recurrence across bars: fraction of bars whose lead interval string repeats earlier
    seen, repeats, bars_with = set(), 0, 0
    for b in range(nbars):
        ps = [lead[k][1] for k in sorted(lead) if k[0] == b]
        if len(ps) < 3:
            continue
        bars_with += 1
        sig = tuple(y - x for x, y in zip(ps, ps[1:]))
        if sig in seen:
            repeats += 1
        seen.add(sig)
    res["lead"]["bars_exact_interval_repeat_share"] = round(repeats / max(1, bars_with), 2)

    # Drums
    drums = [h for h in stems["drums"] if h[0] >= start - 0.05]
    by_kind = {}
    for kind in ("kick", "snare", "hat"):
        c = Counter()
        for b in range(nbars):
            slots = {int(round((h[0] - start) / beat * 4)) % 16 for h in drums if h[1] == kind and
                     b == int(round((h[0] - start) / beat * 4)) // 16 and h[2] > 0.3}
            c[mask(slots)] += 1
        by_kind[kind] = top(c, 3, 2)
    res["drums"] = by_kind

    # Form
    chroma = bar_chroma(stems["other"] + stems["bass"], nbars, bpm, start)
    sim, periods = loop_period(chroma)
    periods = periods[:3] + [(p, float(np.mean([sim[i, i + p] for i in range(nbars - p)])))
                             for p in (4, 8, 12, 16) if p <= nbars // 2 and p not in [q for q, _ in periods[:3]]]
    res["form"] = {"period_candidates_bars": [[p, round(s, 2)] for p, s in periods],
                   "section_boundaries_bars": sections(sim)}
    return res


if __name__ == "__main__":
    d, t, bpm, start, tonic, mode = sys.argv[1:7]
    print(json.dumps(analyze(d, t, float(bpm), float(start), int(tonic), mode), indent=1))


def guess_key(directory, track):
    """Tonic and mode from bass-weighted pitch classes (low confidence, check by ear)."""
    st = load(directory, track)
    hist = np.zeros(12)
    for name, w in (("bass", 2.0), ("other", 1.0), ("vocals", 0.5)):
        for s, e, p, a in st[name]:
            hist[p % 12] += w * min(e - s, 2.0)
    best = max(((sum(hist[(t + i) % 12] for i in SCALES[m]) + 0.6 * hist[t], t, m)
                for t in range(12) for m in SCALES), key=lambda x: x[0])
    return best[1], best[2]
