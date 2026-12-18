"""Grammar driven composer: form, motifs, chords, then bass, accompaniment, lead and drums."""
import argparse
import json
import random
import struct
from pathlib import Path
from typing import NamedTuple

TPQ = 480  # MIDI ticks per quarter note
GM_DRUMS = {"kick": 36, "snare": 38, "hat": 42}

DEFAULT_GRAMMAR = {
    "name": "default",
    "tempo_bpm": [96, 124],
    "steps_per_bar": 16,
    "forms": [{"sections": "AABA", "bars_per_section": [4, 8], "weight": 3},
              {"sections": "ABAB", "bars_per_section": [4, 8], "weight": 1}],
    "tonics": [38, 40, 41, 43],
    "modes": {"minor": {"scale": [0, 2, 3, 5, 7, 8, 10], "weight": 3},
              "major": {"scale": [0, 2, 4, 5, 7, 9, 11], "weight": 2}},
    "progressions": {"minor": [[0, 5, 3, 4], [0, 3, 6, 4], [0, 2, 5, 4]],
                     "major": [[0, 4, 5, 3], [0, 5, 3, 4], [0, 3, 4, 0]]},
    "motif": {
        "length_bars": [1, 2],
        "rhythm_cells": {"x..x..x...x.x...": 3, "x.x...x.x...x.x.": 2,
                         "x...x.x.x...x...": 2, "x..x.x..x.x.x...": 2},
        "interval_weights": {"-3": 1, "-2": 3, "-1": 5, "0": 2, "1": 5, "2": 3, "3": 1},
        "register": [60, 84],
        "develop": {"repeat": 3, "sequence": 3, "vary": 2, "invert": 1},
    },
    "bass": {"patterns": {"x.......x.x.....": 3, "x...x...x...x...": 2, "x.x.x.x.x.x.x.x.": 1},
             "register": [28, 47], "fifth_chance": 0.25},
    "accompaniment": {"figures": {"arp_up": 2, "arp_down": 1, "alberti": 2, "block": 1, "pulse": 1},
                      "register": [48, 67]},
    "percussion": {"kick": {"x...x...x...x...": 3, "x.....x.x.......": 2},
                   "snare": {"....x.......x...": 3},
                   "hat": {"x.x.x.x.x.x.x.x.": 2, "xxxxxxxxxxxxxxxx": 1},
                   "fill_chance": 0.5},
    "layers": {"lead": {"channel": 0, "program": 80, "velocity": 88},
               "accompaniment": {"channel": 1, "program": 4, "velocity": 60},
               "bass": {"channel": 2, "program": 38, "velocity": 84},
               "percussion": {"channel": 9, "velocity": 80}},
}


class Note(NamedTuple):
    start: int  # absolute step
    dur: int  # steps
    pitch: int
    velocity: int


class Piece(NamedTuple):
    bpm: int
    steps_per_bar: int
    bars: int
    form: str
    mode: str
    tonic: int
    layers: dict  # layer name -> [Note]
    grammar: dict
    seed: object = None


def load_grammar(path=None):
    """Read a grammar file; keys it omits fall back to DEFAULT_GRAMMAR."""
    grammar = json.loads(Path(path).read_text()) if path else {}
    return {**DEFAULT_GRAMMAR, **grammar}


def pick(rng, table):
    keys = list(table)
    weights = [table[k].get("weight", 1) if isinstance(table[k], dict) else table[k] for k in keys]
    return rng.choices(keys, weights)[0]


def onsets(pattern):
    return [i for i, c in enumerate(pattern) if c == "x"]


class Scale:
    """Scale degrees as integers, 0 is the tonic, n is one octave up."""

    def __init__(self, tonic, steps):
        self.pc = tonic % 12
        self.steps = list(steps)
        self.n = len(self.steps)

    def midi(self, degree):
        return 12 + self.pc + 12 * (degree // self.n) + self.steps[degree % self.n]

    def span(self, low, high):
        degrees = [d for d in range(-30, 80) if low <= self.midi(d) <= high]
        return degrees[0], degrees[-1]

    def chord_tones(self, root):
        return [root, root + 2, root + 4]

    def nearest_chord_tone(self, degree, root, lo=-99, hi=99):
        return min((d for k in range(-6, 7) for o in (0, 2, 4)
                    if lo <= (d := root + k * self.n + o) <= hi),
                   key=lambda d: (abs(d - degree), d))


def with_durations(steps_and_degrees, spb):
    out = []
    for i, (step, degree) in enumerate(steps_and_degrees):
        end = steps_and_degrees[i + 1][0] if i + 1 < len(steps_and_degrees) else spb
        out.append((step, max(1, end - step), degree))
    return out


def make_motif(g, rng, scale, lo, hi):
    """A motif is a list of bars, each a list of (step, dur, degree)."""
    m = g["motif"]
    spb = g["steps_per_bar"]
    bars = rng.randint(*m["length_bars"])
    start = rng.randrange(lo, hi + 1)
    degree = scale.nearest_chord_tone(start, 0)
    degree = max(lo, min(hi, degree))
    out = []
    for _ in range(bars):
        steps = onsets(pick(rng, m["rhythm_cells"])) or [0]
        notes = []
        for step in steps:
            move = int(pick(rng, m["interval_weights"]))
            if not lo <= degree + move <= hi:
                move = -move
            degree = max(lo, min(hi, degree + move))
            notes.append((step, degree))
        out.append(with_durations(notes, spb))
    return out


def develop_bar(bar, op, rng, lo, hi, spb):
    clamp = lambda d: max(lo, min(hi, d))
    if op == "repeat":
        return list(bar)
    if op == "sequence":
        k = rng.choice((-2, -1, 1, 2))
        return [(s, d, clamp(p + k)) for s, d, p in bar]
    if op == "invert":
        pivot = bar[0][2]
        return [(s, d, clamp(2 * pivot - p)) for s, d, p in bar]
    # vary: nudge one pitch, sometimes drop one inner onset
    notes = [(s, p) for s, _, p in bar]
    j = rng.randrange(len(notes))
    notes[j] = (notes[j][0], clamp(notes[j][1] + rng.choice((-2, -1, 1, 2))))
    if len(notes) > 2 and rng.random() < 0.4:
        del notes[rng.randrange(1, len(notes))]
    return with_durations(notes, spb)


def compose(grammar, rng, seed=None):
    """Build a Piece. All randomness comes from rng, so a seeded rng reproduces it."""
    g = {**DEFAULT_GRAMMAR, **grammar}
    spb = g["steps_per_bar"]
    form = pick(rng, {i: f for i, f in enumerate(g["forms"])})
    form = g["forms"][form]
    letters = form["sections"]
    options = [k for k in range(form["bars_per_section"][0], form["bars_per_section"][1] + 1)
               if 16 <= k * len(letters) <= 32]
    per = rng.choice(options) if options else max(2, 16 // len(letters))
    bars = per * len(letters)
    mode = pick(rng, g["modes"])
    scale = Scale(rng.choice(g["tonics"]), g["modes"][mode]["scale"])
    bpm = rng.randint(*g["tempo_bpm"])
    m = g["motif"]
    lo, hi = scale.span(*m["register"])
    loops = g["progressions"][mode]
    motifs, progs = {}, {}
    roots = []  # chord root degree per bar
    lead_bars = []
    for index, letter in enumerate(letters):
        if letter not in motifs:
            motifs[letter] = make_motif(g, rng, scale, lo, hi)
            progs[letter] = rng.choice(loops)
        motif, loop = motifs[letter], progs[letter]
        for i in range(per):
            root = loop[i % len(loop)]
            last_of_section = i == per - 1
            if last_of_section and index == len(letters) - 1:
                root = 0
            elif last_of_section and rng.random() < 0.5:
                root = 4 % scale.n
            roots.append(root)
            if i < len(motif):
                bar = list(motif[i])
            else:
                bar = develop_bar(motif[i % len(motif)], pick(rng, m["develop"]), rng, lo, hi, spb)
            bar = [(s, d, p) for s, d, p in bar]
            if last_of_section:  # cadence: land on a chord tone of the closing chord
                s, d, p = bar[-1]
                bar[-1] = (s, d, scale.nearest_chord_tone(p, root, lo, hi))
            lead_bars.append(bar)
    layers = {name: [] for name in ("lead", "accompaniment", "bass", "percussion")}
    cfg = g["layers"]

    def vel(layer, step):
        return max(1, min(127, cfg[layer]["velocity"] + (6 if step % 4 == 0 else 0) + rng.randint(-3, 3)))

    for bar_index, bar in enumerate(lead_bars):
        base = bar_index * spb
        root = roots[bar_index]
        for s, d, p in bar:
            if s % (spb // 2) == 0 and rng.random() < 0.6:
                p = scale.nearest_chord_tone(p, root, lo, hi)
            layers["lead"].append(Note(base + s, d, scale.midi(p), vel("lead", s)))
    # bass
    b = g["bass"]
    bass_pattern = {}
    for bar_index in range(bars):
        letter = letters[bar_index // per]
        bass_pattern.setdefault(letter, onsets(pick(rng, b["patterns"])))
        steps = bass_pattern[letter]
        for i, s in enumerate(steps):
            deg = roots[bar_index] + (4 if bar_index < bars - 1 and rng.random() < b["fifth_chance"] else 0)
            pitch = scale.midi(deg)
            pitch = b["register"][0] + (pitch - b["register"][0]) % 12
            end = steps[i + 1] if i + 1 < len(steps) else spb
            layers["bass"].append(Note(bar_index * spb + s, max(1, end - s - 0), pitch, vel("bass", s)))
    # accompaniment
    a = g["accompaniment"]
    figure_for = {}
    for bar_index in range(bars):
        letter = letters[bar_index // per]
        figure = figure_for.setdefault(letter, pick(rng, a["figures"]))
        tones = []
        for t in scale.chord_tones(roots[bar_index]):
            pitch = scale.midi(t)
            tones.append(a["register"][0] + (pitch - a["register"][0]) % 12)
        tones.sort()
        base = bar_index * spb
        eighth = spb // 8
        if figure == "block":
            events = [(0, spb, tones)]
        elif figure == "pulse":
            events = [(spb // 4, eighth * 2, tones), (3 * spb // 4, eighth * 2, tones)]
        else:
            cycle = {"arp_up": tones + [tones[1]],
                     "arp_down": [tones[2], tones[1], tones[0], tones[1]],
                     "alberti": [tones[0], tones[2], tones[1], tones[2]]}[figure]
            events = [(i * eighth, eighth, [cycle[i % len(cycle)]]) for i in range(8)]
        for s, d, chord in events:
            for pitch in chord:
                layers["accompaniment"].append(Note(base + s, d, pitch, vel("accompaniment", s)))
    # percussion
    p = g["percussion"]
    kit = {}
    for part in GM_DRUMS:
        kit[part] = onsets(pick(rng, p[part]))
    for bar_index in range(bars):
        base = bar_index * spb
        fill = (bar_index % per == per - 1 and rng.random() < p["fill_chance"])
        for part, steps in kit.items():
            if fill and part == "snare":
                steps = steps + [spb * k // 16 for k in (12, 13, 14, 15)]
            for s in sorted(set(steps)):
                layers["percussion"].append(Note(base + s, 1, GM_DRUMS[part], vel("percussion", s)))
    return Piece(bpm, spb, bars, letters, mode, scale.pc, layers, g, seed)


# ---- MIDI files -------------------------------------------------------------

def vlq(n):
    out = [n & 0x7F]
    while n := n >> 7:
        out.append((n & 0x7F) | 0x80)
    return bytes(reversed(out))


def track(events):
    """events: (tick, order, bytes). Returns a track chunk."""
    data, last = b"", 0
    for tick, _, raw in sorted(events, key=lambda e: (e[0], e[1])):
        data += vlq(tick - last) + raw
        last = tick
    data += vlq(0) + b"\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(data)) + data


def to_midi(piece):
    tps = TPQ * 4 // piece.steps_per_bar  # ticks per step
    tempo = round(60_000_000 / piece.bpm)
    name = f"composer {piece.form} {piece.mode}".encode()
    tracks = [track([(0, 0, b"\xff\x03" + bytes([len(name)]) + name),
                     (0, 1, b"\xff\x51\x03" + tempo.to_bytes(3, "big")),
                     (0, 2, b"\xff\x58\x04\x04\x02\x18\x08")])]
    for layer, notes in piece.layers.items():
        cfg = piece.grammar["layers"][layer]
        ch = cfg["channel"]
        events = [(0, 0, b"\xff\x03" + bytes([len(layer)]) + layer.encode())]
        if layer != "percussion":
            events.append((0, 1, bytes([0xC0 | ch, cfg["program"]])))
        for n in notes:
            events.append((n.start * tps, 3, bytes([0x90 | ch, n.pitch, n.velocity])))
            events.append(((n.start + n.dur) * tps - 1, 2, bytes([0x80 | ch, n.pitch, 0])))
        tracks.append(track(events))
    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), TPQ)
    return header + b"".join(tracks)


def read_midi(data):
    """Return (ticks_per_quarter, [(tick, dur, pitch, channel)]) from a format 0 or 1 file."""
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    _, ntracks, tpq = struct.unpack(">HHH", data[8:14])
    pos, notes = 14, []
    for _ in range(ntracks):
        if data[pos:pos + 4] != b"MTrk":
            break
        size = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        i, end, tick, status, open_ = pos + 8, pos + 8 + size, 0, 0, {}
        while i < end:
            delta = 0
            while True:
                b = data[i]
                i += 1
                delta = (delta << 7) | (b & 0x7F)
                if not b & 0x80:
                    break
            tick += delta
            if data[i] == 0xFF:
                length, i2 = data[i + 2], i + 3
                if length & 0x80:  # multi byte length
                    length, i2 = 0, i + 2
                    while True:
                        b = data[i2]
                        i2 += 1
                        length = (length << 7) | (b & 0x7F)
                        if not b & 0x80:
                            break
                i = i2 + length
                continue
            if data[i] in (0xF0, 0xF7):
                length, i2 = 0, i + 1
                while True:
                    b = data[i2]
                    i2 += 1
                    length = (length << 7) | (b & 0x7F)
                    if not b & 0x80:
                        break
                i = i2 + length
                continue
            if data[i] & 0x80:
                status = data[i]
                i += 1
            kind, ch = status & 0xF0, status & 0x0F
            size_ = 1 if kind in (0xC0, 0xD0) else 2
            a = data[i]
            v = data[i + 1] if size_ == 2 else 0
            i += size_
            if kind == 0x90 and v:
                open_[(ch, a)] = tick
            elif kind == 0x80 or (kind == 0x90 and not v):
                start = open_.pop((ch, a), None)
                if start is not None:
                    notes.append((start, tick - start, a, ch))
        pos = end
    return tpq, sorted(notes)


# ---- originality ------------------------------------------------------------

def melody(notes):
    """Highest note at each onset: [(onset_ticks, pitch)]."""
    top = {}
    for tick, _, pitch, _ in notes:
        top[tick] = max(top.get(tick, 0), pitch)
    return sorted(top.items())


def lines_of(notes, tpq, spb):
    """Split notes into non drum channel lines, as [(step, pitch)] on the grammar's step grid."""
    by_channel = {}
    for note in notes:
        if note[3] != 9:
            by_channel.setdefault(note[3], []).append(note)
    out = []
    for channel, group in sorted(by_channel.items()):
        line = melody(group)
        out.append([(round(t * spb / (4 * tpq)), p) for t, p in line])
    return out


def intervals(line):
    return [b[1] - a[1] for a, b in zip(line, line[1:])]


def longest_common_run(a, b):
    """Longest common substring of two sequences: (length, end index in a)."""
    best, end, previous = 0, 0, [0] * (len(b) + 1)
    for i, x in enumerate(a, 1):
        row = [0] * (len(b) + 1)
        for j, y in enumerate(b, 1):
            if x == y:
                row[j] = previous[j - 1] + 1
                if row[j] > best:
                    best, end = row[j], i
        previous = row
    return best, end


def bar_signatures(line, spb):
    bars = {}
    for step, _ in line:
        bars.setdefault(step // spb, set()).add(step % spb)
    if not bars:
        return []
    return [tuple(sorted(bars.get(i, ()))) for i in range(max(bars) + 1)]


def ngrams(line, spb, n=4):
    grams = set()
    pairs = [(b[1] - a[1], min(8, (b[0] - a[0]))) for a, b in zip(line, line[1:])]
    for i in range(len(pairs) - n + 1):
        grams.add(tuple(pairs[i:i + n]))
    return grams


class Report(NamedTuple):
    ok: bool
    melodic_bars: float  # longest shared interval run, in bars of our line
    rhythm_run: int  # longest run of identical bar rhythms, in bars
    overlap: float  # share of our 4-grams found in the reference
    reason: str


def check_original(piece, references, max_bars=4, max_overlap=0.3):
    """Compare lead and bass lines against reference MIDI notes.

    references: list of (tpq, notes) from read_midi. Fails on a shared melodic run or
    identical rhythm run of max_bars bars or more, or when the n-gram overlap exceeds max_overlap.
    """
    spb = piece.steps_per_bar
    worst = Report(True, 0.0, 0, 0.0, "ok")
    mine = []
    for layer in ("lead", "bass"):
        line = sorted({n.start: n.pitch for n in sorted(piece.layers[layer], key=lambda n: (n.start, n.pitch))}.items())
        mine.append(line)
    refs = [line for tpq, notes in references for line in lines_of(notes, tpq, spb)]
    ref_grams = set()
    for line in refs:
        ref_grams |= ngrams(line, spb)
    melodic, rhythm, overlap = 0.0, 0, 0.0
    for line in mine:
        if len(line) < 5:
            continue
        mi = intervals(line)
        sigs = bar_signatures(line, spb)
        mine_grams = ngrams(line, spb)
        if mine_grams and ref_grams:
            overlap = max(overlap, len(mine_grams & ref_grams) / len(mine_grams))
        for ref in refs:
            if len(ref) < 5:
                continue
            length, end = longest_common_run(mi, intervals(ref))
            if length:
                span = (line[end][0] - line[end - length][0]) / spb
                melodic = max(melodic, span)
            rsigs = bar_signatures(ref, spb)
            rgrams = {tuple(rsigs[i:i + max_bars]) for i in range(len(rsigs) - max_bars + 1)}
            for i in range(len(sigs) - max_bars + 1):
                window = tuple(sigs[i:i + max_bars])
                if (len(set(window)) >= 2 and all(len(s) >= 3 for s in window)
                        and window in rgrams):
                    rhythm = max(rhythm, max_bars)
    reason = "ok"
    if melodic >= max_bars:
        reason = f"melodic match of {melodic:.1f} bars"
    elif rhythm >= max_bars:
        reason = f"rhythm match of {rhythm} bars"
    elif overlap > max_overlap:
        reason = f"4-gram overlap {overlap:.2f} over {max_overlap}"
    return Report(reason == "ok", melodic, rhythm, overlap, reason)


def load_references(path):
    p = Path(path)
    files = sorted(p.rglob("*.mid")) + sorted(p.rglob("*.midi")) if p.is_dir() else [p]
    return [read_midi(f.read_bytes()) for f in files]


def generate(grammar, seed, references=(), attempts=20, **limits):
    """Compose from seed; when a reference matches, retry with the next derived seed."""
    report = None
    for attempt in range(attempts):
        rng = random.Random(seed * 1000 + attempt)
        piece = compose(grammar, rng, seed=(seed, attempt))
        report = check_original(piece, references, **limits) if references else Report(True, 0, 0, 0, "no reference")
        if report.ok:
            return piece, report
    raise RuntimeError(f"no original piece in {attempts} attempts: {report.reason}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--grammar", help="grammar JSON, default built in")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="out/composer.mid")
    ap.add_argument("--reference", help="MIDI file or folder to stay original against")
    ap.add_argument("--attempts", type=int, default=20)
    ap.add_argument("--max-overlap", type=float, default=0.3)
    args = ap.parse_args(argv)
    refs = load_references(args.reference) if args.reference else []
    piece, report = generate(load_grammar(args.grammar), args.seed, refs, args.attempts,
                             max_overlap=args.max_overlap)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(to_midi(piece))
    print(f"{out}: {piece.form} {piece.bars} bars {piece.mode} {piece.bpm} bpm, "
          f"seed {piece.seed}, originality {report.reason}")


if __name__ == "__main__":
    main()
