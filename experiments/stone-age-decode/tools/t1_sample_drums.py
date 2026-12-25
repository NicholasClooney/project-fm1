"""t1's drum layer played from freely licensed drum samples.

    python -I tools/t1_sample_drums.py match  <templates folder> <kit.json> <matches.json> [sound ...]
    python -I tools/t1_sample_drums.py choose <matches.json> <M90 t1_drums_notes.json> <kit.json> <target.wav> <original.wav> <classes.json> <voice ...>
    python -I tools/t1_sample_drums.py check  <templates folder> <kit.json>
    python -I tools/t1_sample_drums.py level  <original.wav> <classes.json> <kit.json>
    python -I tools/t1_sample_drums.py notes  <M90 t1_drums_notes.json> <kit.json> <target.wav> <notes.json>
    python -I tools/t1_sample_drums.py render <kit.json> <notes.json> <out.wav> [--only name,name]
    python -I tools/t1_sample_drums.py hits   <original.wav> <classes.json> <kit.json> <out folder>

The kit (drums/t1-samples/kit.json) names one sample per drum sound: bank,
sample, pitch shift, optional extra decay and filters, gain and pan. The
banks are SoundFonts fetched by tools/t1_sample_fetch.py into
scratch/t1-sample-banks/. `match` ranks every drum kit sample of the banks
against the averaged hits of the original, `choose` tries those candidates
inside the whole layer and keeps the closest, `check` prints how far each
chosen voice is from its template, `level` sets each voice's gain from one
catalogued hit, `notes` gives every strike of the detected pattern a level
for this kit, `render` writes the layer (no game audio in it) and `hits`
writes original-then-ours pairs (game audio: never into the repository).
Each run loads both banks (about 2 GB): never run more than two at once.
See docs/research/t1-sample-drums.md.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_sample_bank as bank

SR = 44100
BAR = 105808  # samples per bar of t1 (100.03 BPM)
BARS = 28
EIGHTH = 13226  # samples per 8th note
SWING = 7938  # an off-16th sits 0.30 beat after its 8th
OVERSAMPLE = 4  # samples are read from a copy at 4 times their rate
MAX_NOTE = 2.0  # seconds of a sample that are ever played
FADE = 0.012  # seconds a cut note takes to fall silent
TEMPLATE_SR = 22050
TEMPLATE_PRE = 64  # template samples before the onset
# Every note passes this band: the original holds nothing above 11.025 kHz.
BAND = np.vstack([signal.butter(2, 28, btype="high", fs=SR, output="sos"),
                  signal.ellip(8, 0.1, 60, 10600, btype="low", fs=SR, output="sos")])
BANK_DIR = Path(__file__).resolve().parent.parent / "scratch" / "t1-sample-banks"

# Sample families by name, so a snare is never offered as a hand drum.
METAL = r"hat|hh|cymbal|crash|crsh|ride|splash|china|tamb|shaker|maraca|cabasa|bell|triangle|jingle|sleigh|chime|tree"
OTHER = r"whistle|clap|scratch|vibra|guiro|cuica|quica|snare|snr|brush|click|metronome|dead air|stick|castanet"
WOOD = r"clave|wood|block|rim|stick|castanet|cowbell|cow bell|agogo|bongo|timbale"
FAMILY = {  # sound -> (pattern, True when the name must match / False when it must not)
    "hat": (METAL, True), "hat2": (METAL, True), "shaker": (METAL, True),
    "clave": (WOOD, True),
}
DRUM_FAMILY = (METAL + "|" + OTHER, False)
SHIFT_RANGE = {"low": (-26, 6), "kick": (-26, 6)}  # semitones searched; others -12..12
DECAYS = (None, 0.2, 0.1, 0.06, 0.035, 0.02)  # extra decay time constants tried, seconds


def step_pos(step):
    """Sample offset of 16th step 0..15 inside a bar, on t1's swing."""
    return (step // 2) * EIGHTH + (step % 2) * SWING


def hit_pos(bar, step):
    """Sample position of a 1-based bar and a 0-based step."""
    return (bar - 1) * BAR + step_pos(step)


# ---------- samples

class Sample:
    """One bank sample, trimmed to its onset and oversampled for pitch shifting."""

    def __init__(self, name, data, sr, uses=()):
        self.name, self.sr, self.uses = name, sr, list(uses)
        data = np.asarray(data, float)[:int(sr * (MAX_NOTE * 4 + 0.5))]
        loud = np.abs(data) > 0.05 * np.abs(data).max()
        data = data[max(0, int(np.argmax(loud)) - 2):]
        self.up = signal.resample_poly(data, OVERSAMPLE, 1)
        self._lowpassed = {}

    def _source(self, ratio):
        """Oversampled data, low-passed when it is read faster than it was recorded."""
        if ratio <= 1.0:
            return self.up
        key = round(ratio, 2)
        if key not in self._lowpassed:
            sos = signal.butter(8, min(0.99, 0.9 / (OVERSAMPLE * key)), output="sos")
            self._lowpassed[key] = signal.sosfiltfilt(sos, self.up)
        return self._lowpassed[key]

    def play(self, shift, n, glide=None):
        """n samples at 44.1 kHz, shift semitones up.

        glide = (from, to, seconds[, start]): semitones added on top, moving
        in a straight line over `seconds`, beginning `start` seconds in.
        """
        if glide is None:
            ratio = 2 ** (shift / 12) * self.sr / SR
            idx = np.arange(n) * ratio * OVERSAMPLE
        else:
            t = np.arange(n) / SR
            start = glide[3] if len(glide) > 3 else 0.0
            bend = glide[0] + (glide[1] - glide[0]) * np.clip((t - start) / glide[2], 0, 1)
            rates = 2 ** ((shift + bend) / 12) * self.sr / SR
            ratio = float(rates.max())
            idx = np.concatenate([[0.0], np.cumsum(rates[:-1])]) * OVERSAMPLE
        src = self._source(ratio)
        idx = idx[idx < len(src) - 1]
        out = np.zeros(n)
        out[:len(idx)] = np.interp(idx, np.arange(len(src)), src)
        return out

    def seconds(self, shift):
        return len(self.up) / OVERSAMPLE / self.sr / 2 ** (shift / 12)


def shape(x, decay=None, highpass=None, lowpass=None, release=None):
    """Optional extra exponential decay (time constant, seconds) and gentle filters.

    release = (start, time constant): a second decay that begins `start` seconds in.
    """
    if decay:
        x = x * np.exp(-np.arange(len(x)) / (decay * SR))
    if release:
        x = x * np.exp(-np.maximum(0.0, np.arange(len(x)) / SR - release[0]) / release[1])
    if highpass:
        x = signal.sosfilt(signal.butter(2, highpass, btype="high", fs=SR, output="sos"), x)
    if lowpass:
        x = signal.sosfilt(signal.butter(2, lowpass, btype="low", fs=SR, output="sos"), x)
    return x


class Kit:
    """The kit file with its bank samples loaded."""

    def __init__(self, path, bank_dir=None, check=True):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text())
        self.voices = {v["name"]: v for v in self.data["voices"]}
        self.bank_dir = Path(bank_dir or BANK_DIR)
        self.check = check
        self._pools, self._samples, self._notes = {}, {}, {}

    def pool(self, bank_name):
        """Every decodable sample of a bank, by name (first of a name wins)."""
        if bank_name not in self._pools:
            info = self.data["banks"][bank_name]
            path = self.bank_dir / info["file"]
            if self.check and bank.sha256(path) != info["sha256"]:
                raise ValueError("%s does not match the kit's SHA-256" % path)
            pool = {}
            for s in bank.read(path):
                if s["data"] is not None and len(s["data"]) > 64 and np.abs(s["data"]).max() > 0:
                    pool.setdefault(s["name"], s)
            self._pools[bank_name] = pool
        return self._pools[bank_name]

    def sample(self, bank_name, name):
        key = (bank_name, name)
        if key not in self._samples:
            s = self.pool(bank_name)[name]
            self._samples[key] = Sample(name, s["data"], s["sr"], s["uses"])
        return self._samples[key]

    def note(self, name, level_db=0.0, hold=None):
        """Mono samples of one note at mixer gain, starting at its onset. hold: seconds until it is cut."""
        v = self.voices[name]
        hold = v.get("gate", hold)
        key = (name, round(level_db, 2), None if hold is None else round(hold, 4))
        if key not in self._notes:
            smp = self.sample(v["bank"], v["sample"])
            glide = v.get("glide")
            top = v["shift_st"] + (max(glide[:2]) if glide else 0)
            seconds = min(MAX_NOTE, smp.seconds(top) + 0.05)
            if hold is not None:
                seconds = min(seconds, hold + FADE)
            x = smp.play(v["shift_st"], int(seconds * SR), glide)
            x = shape(x, v.get("decay"), v.get("highpass"), v.get("lowpass"), v.get("release"))
            x = signal.sosfilt(BAND, x)
            if hold is not None:
                fade = int(FADE * SR)
                x[-fade:] *= np.linspace(1, 0, fade)
            else:
                x[-64:] *= np.linspace(1, 0, 64)
            self._notes[key] = x * 10 ** ((v.get("gain_db", 0.0) + level_db) / 20)
        return self._notes[key]

    def start(self, note):
        """Sample position of a note: its grid step, the voice's offset and the stroke delay of a roll."""
        v = self.voices[note["voice"]]
        return hit_pos(note["bar"], note["step"]) + int(round((v.get("offset_ms", 0.0) / 1000 + v.get("delay", 0.0)) * SR))

    def layer(self, notes, length, only=None):
        """Stereo drum layer. Pan is (L-R)/(L+R); the mono sum keeps the voice's level."""
        out = np.zeros((length, 2))
        for n in notes:
            if only and n["voice"] not in only:
                continue
            x = self.note(n["voice"], n["level_db"], n.get("hold"))
            start = self.start(n)
            if start < 0:
                x, start = x[-start:], 0
            end = min(length, start + len(x))
            if end <= start:
                continue
            pan = self.voices[n["voice"]].get("pan", 0.0)
            out[start:end, 0] += x[:end - start] * (1 + pan)
            out[start:end, 1] += x[:end - start] * (1 - pan)
        return out

    def save(self):
        self.path.write_text(json.dumps(self.data, indent=1) + "\n")


def load_notes(path):
    return json.loads(Path(path).read_text())["notes"]


# ---------- matching samples to the original's hits

class Features:
    """Level-blind distance between a template hit and a candidate, inside the sound's band.

    Two parts, both mean absolute dB: band energies over time (11.6 ms
    frames, third-octave bands) and the fine spectrum of the whole window
    (twelfth-octave bands), so both the envelope and the pitch count.
    """
    NFFT, HOP, PAD, FINE = 512, 128, 8192, 65536
    FLOOR, LOUD = 40.0, 25.0

    def __init__(self, n, lo, hi):
        self.n = n
        f = np.fft.rfftfreq(self.PAD, 1 / SR)
        edges = np.geomspace(lo, hi, max(4, int(round(np.log2(hi / lo) * 3))) + 1)
        self.time_bands = np.array([(f >= a) & (f < b) for a, b in zip(edges[:-1], edges[1:])], float)
        f = np.fft.rfftfreq(self.FINE, 1 / SR)
        edges = np.geomspace(lo, hi, max(8, int(round(np.log2(hi / lo) * 12))) + 1)
        self.fine_index = np.searchsorted(f, edges)
        self.frames = np.arange(self.NFFT)[None, :] + self.HOP * np.arange(1 + (n - self.NFFT) // self.HOP)[:, None]

    def of(self, x):
        spec = np.abs(np.fft.rfft(x[self.frames] * np.hanning(self.NFFT), self.PAD, axis=1)) ** 2
        over_time = 10 * np.log10(spec @ self.time_bands.T + 1e-16)
        fine = np.abs(np.fft.rfft(x[:self.n] * np.hanning(self.n), self.FINE)) ** 2
        cum = np.concatenate([[0.0], np.cumsum(fine)])
        i = self.fine_index
        fine = 10 * np.log10((cum[np.maximum(i[1:], i[:-1] + 1)] - cum[i[:-1]]) + 1e-16)
        return over_time, fine

    def distance(self, target, cand):
        """(distance in dB, gain in dB that brings the candidate to the target)."""
        total, gain = 0.0, 0.0
        for t, c in zip(target, cand):
            floor = t.max() - self.FLOOR
            loud = t > t.max() - self.LOUD
            off = float(np.median((t - c)[loud]))
            total += float(np.abs(np.maximum(t, floor) - np.maximum(c + off, floor)).mean())
            gain = off  # the fine spectrum's gain is returned
        return total, gain


def template_44k(t):
    """A 22.05 kHz template at 44.1 kHz; its onset sits at 2 * TEMPLATE_PRE."""
    return signal.resample_poly(t, 2, 1)


def allowed(sound, sample_name):
    pattern, must = FAMILY.get(sound, DRUM_FAMILY)
    return bool(re.search(pattern, sample_name.lower())) == must


def candidates(kit):
    """Every drum kit sample of the kit's banks: (bank name, Sample)."""
    out = []
    for bank_name in kit.data["banks"]:
        for name, s in sorted(kit.pool(bank_name).items()):
            if s["uses"] and not any("SFX" in u for u in s["uses"]):
                out.append((bank_name, Sample(name, s["data"], s["sr"], s["uses"])))
    return out


def match_sound(sound, template, lo, hi, cands, top=16):
    """Best (distance, bank, sample, shift, decay, lag ms, gain dB) per candidate, closest first."""
    hi = min(hi, 10800)
    target = template_44k(template)
    feats = Features(len(target), lo, hi)
    tf = feats.of(target)
    pre = 2 * TEMPLATE_PRE
    smin, smax = SHIFT_RANGE.get(sound, (-12, 12))

    def score(smp, shift, decay, lag=0):
        x = np.zeros(len(target))
        body = shape(smp.play(shift, len(target) - pre - lag), decay)
        x[pre + lag:] = body
        return feats.distance(tf, feats.of(x))

    rows = []
    for bank_name, smp in cands:
        if not allowed(sound, smp.name):
            continue
        best = min((score(smp, st, None)[0], st) for st in np.arange(smin, smax + 0.01, 0.5))
        rows.append((best[0], best[1], bank_name, smp))
    rows.sort(key=lambda r: r[0])
    out = []
    for _, st0, bank_name, smp in rows[:top * 2]:
        best = None
        for st in np.arange(st0 - 0.4, st0 + 0.41, 0.1):
            for decay in DECAYS:
                d, g = score(smp, st, decay)
                if best is None or d < best[0]:
                    best = (d, st, decay, 0, g)
        for lag in (-88, -44, 44, 88, 132):  # samples, -2 to +3 ms
            if pre + lag < 0:
                continue
            d, g = score(smp, best[1], best[2], lag)
            if d < best[0]:
                best = (d, best[1], best[2], lag, g)
        out.append(dict(distance_db=round(best[0], 2), bank=bank_name, sample=smp.name, shift_st=round(float(best[1]), 2),
                        decay=best[2], lag_ms=round(best[3] / SR * 1000, 1), gain_db=round(best[4], 1), uses=smp.uses[:3]))
    out.sort(key=lambda r: r["distance_db"])
    return out[:top]


def cmd_match(a):
    kit = Kit(a.kit)
    folder = Path(a.templates)
    templates = np.load(folder / "templates.npz")
    meta = json.loads((folder / "templates.json").read_text())
    cands = candidates(kit)
    print(len(cands), "drum kit samples", file=sys.stderr)
    out_path = Path(a.out)
    result = json.loads(out_path.read_text()) if out_path.exists() else {}
    for sound in a.sounds or list(meta):
        rows = match_sound(sound, templates[sound], meta[sound]["lo"], meta[sound]["hi"], cands)
        result[sound] = rows
        print(sound)
        for r in rows:
            print("  %5.2f dB  %-18s %-22s %+6.2f st  decay %-5s lag %+.1f ms  %s" % (
                r["distance_db"], r["bank"], r["sample"], r["shift_st"], r["decay"], r["lag_ms"], r["uses"][:1]), flush=True)
        out_path.write_text(json.dumps(result, indent=1) + "\n")


def voice_distance(kit, sound, template, lo, hi):
    """Distance in dB of a kit voice as it plays (shift, decay, filters, offset) to its sound's template."""
    v = kit.voices[sound]
    target = template_44k(template)
    feats = Features(len(target), lo, min(hi, 10800))
    at = 2 * TEMPLATE_PRE + int(round(v.get("offset_ms", 0.0) / 1000 * SR))
    x = np.zeros(len(target))
    smp = kit.sample(v["bank"], v["sample"])
    x[at:] = shape(smp.play(v["shift_st"], len(target) - at, v.get("glide")), v.get("decay"), v.get("highpass"),
                   v.get("lowpass"), v.get("release"))
    return feats.distance(feats.of(target), feats.of(x))[0]


def cmd_check(a):
    """Each kit voice against its sound's template."""
    kit = Kit(a.kit)
    folder = Path(a.templates)
    templates = np.load(folder / "templates.npz")
    meta = json.loads((folder / "templates.json").read_text())
    for sound in meta:
        v = kit.voices.get(sound)
        if v is None:
            continue
        lo, hi = meta[sound]["lo"], min(meta[sound]["hi"], 10800)
        d = voice_distance(kit, sound, templates[sound], lo, hi)
        print("  %-7s %5.2f dB  %5d-%5d Hz  %-18s %-20s %+6.2f st" % (sound, d, lo, hi, v["bank"], v["sample"], v["shift_st"]))


# ---------- note list: where the M90 pattern strikes, how loud our samples must play

SECTIONS = ((1, 4), (5, 12), (13, 20), (21, 24), (25, 28))
FIT_EDGES = np.geomspace(30, 10800, 15)
SLICES = (0.0, 0.04, 0.08)  # a step is compared in three time slices, starting at these seconds
LEVEL_RANGE = (-24.0, 18.0)  # dB against the gain set by `level`; a quieter note is left out


def section_of(bar):
    return next(i for i, (a, b) in enumerate(SECTIONS) if a <= bar <= b)


def band_matrix(nfft=4096):
    f = np.fft.rfftfreq(nfft, 1 / SR)
    return np.array([(f >= lo) & (f < hi) for lo, hi in zip(FIT_EDGES[:-1], FIT_EDGES[1:])], float)


BANDS = band_matrix()


def slice_energies(x):
    """Band energies of one step of mono x, per time slice: one row of features."""
    edges = [int(t * SR) for t in SLICES] + [len(x)]
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        seg = x[a:max(b, a + 256)]
        out.append(BANDS @ (np.abs(np.fft.rfft(seg, 4096)) ** 2))
    return np.concatenate(out)


LEVEL_GRID = np.concatenate([[0.0], 10 ** (np.arange(LEVEL_RANGE[0], LEVEL_RANGE[1] + 0.5, 1.0) / 10)])  # 0 = left out
PEAK_ROOM = 1.2  # no note may peak higher than this times the target's peak in its step
FLOOR_DB = -40.0  # band energies are compared down to this far below the loud ones


def solve_levels(cols, want, have, floor, caps):
    """Energy gain per note of one step. Each note in turn takes the gain of the grid
    that brings the band energies closest to the target in dB, louder bands counting
    more, until none moves."""
    cols = np.array(cols)
    ref = 10 * np.log10(want + floor)
    weight = (want + floor) ** 0.3  # about how loud each band of each slice is
    grids = [LEVEL_GRID[LEVEL_GRID <= max(cap, LEVEL_GRID[1])] for cap in caps]
    gains = np.array([min(1.0, g[-1]) for g in grids])
    for _ in range(6):
        before = gains.copy()
        for i in range(len(cols)):
            rest = have + gains @ cols - gains[i] * cols[i]
            if len(grids[i]) == 1:
                continue
            cost = np.abs(10 * np.log10(rest[None, :] + grids[i][:, None] * cols[i][None, :] + floor) - ref) @ weight
            gains[i] = grids[i][np.argmin(cost)]
        if np.array_equal(before, gains):
            break
    return gains


def fit_levels(kit, source, target):
    """One loudness per note of the source pattern, in dB against the voice's catalogued hit.

    Steps are taken in time order. The notes that start on a step are fitted
    together, on band energies in three time slices compared in dB, to what
    the target holds there on top of the tails of the notes already placed.
    A note never peaks above PEAK_ROOM times the target's peak in its step.
    """
    length = len(target)
    placed = np.zeros(length)
    by_step = {}
    for n in source:
        by_step.setdefault((n["bar"], n["step"]), []).append(n)
    cells = {}
    for bar, step in by_step:
        a = hit_pos(bar, step)
        cells[(bar, step)] = (a, hit_pos(bar, step + 1) if step < 15 else bar * BAR)
    wants = {k: slice_energies(target[a:b]) for k, (a, b) in cells.items()}
    floor = 10 ** (FLOOR_DB / 10) * np.percentile(np.concatenate(list(wants.values())), 95)
    out = []
    for key in sorted(by_step):
        a, b = cells[key]
        group, cols, caps = by_step[key], [], []
        top = PEAK_ROOM * np.abs(target[a:b]).max()
        for n in group:
            x = kit.note(n["voice"], 0.0, n.get("hold"))
            caps.append((top / np.abs(x).max()) ** 2)
            cell = np.zeros(b - a)
            k = kit.start(n) - a
            cell[max(k, 0):k + len(x)] = x[max(-k, 0):b - a - k]
            cols.append(slice_energies(cell))
        gains = solve_levels(cols, wants[key], slice_energies(placed[a:b]), floor, caps)
        for i, n in enumerate(group):
            if kit.voices[n["voice"]].get("fixed_level"):  # a slow sound is not judged by its first step
                gains[i] = 1.0
        for n, g in zip(group, gains):
            if g <= 0:
                continue
            m = dict(n, level_db=float(10 * np.log10(g)))
            out.append(m)
            x = kit.note(m["voice"], m["level_db"], m.get("hold"))
            k = kit.start(m)
            x = x[max(-k, 0):length - k]
            placed[max(k, 0):max(k, 0) + len(x)] += x
    return out


def loop_levels(notes, bars=range(1, BARS + 1)):
    """A sequenced loop repeats its levels: every note takes the median level of its
    voice on the same step of the bars of the same section and parity, and a note
    that sounds in fewer than half of those bars is left out."""
    groups, count = {}, {}
    for bar in bars:
        count[(section_of(bar), bar % 2)] = count.get((section_of(bar), bar % 2), 0) + 1
    for n in notes:
        groups.setdefault((n["voice"], section_of(n["bar"]), n["bar"] % 2, n["step"]), []).append(n["level_db"])
    out = []
    for n in notes:
        key = (n["voice"], section_of(n["bar"]), n["bar"] % 2, n["step"])
        if len(groups[key]) * 2 < count[key[1:3]]:
            continue
        out.append(dict(n, level_db=round(float(np.median(groups[key])), 1)))
    return out


def tame_peaks(kit, notes, target):
    """Lower the notes of a step, the highest-peaking first and 1 dB at a time, until the
    layer peaks no higher there than PEAK_ROOM times the stereo target does."""
    length = len(target)
    out = np.zeros((length, 2))
    by_step = {}
    for n in notes:
        by_step.setdefault((n["bar"], n["step"]), []).append(dict(n))

    def add(n, sign):
        x = kit.note(n["voice"], n["level_db"], n.get("hold"))
        k = kit.start(n)
        x = x[max(-k, 0):length - k]
        k = max(k, 0)
        pan = kit.voices[n["voice"]].get("pan", 0.0)
        out[k:k + len(x), 0] += sign * x * (1 + pan)
        out[k:k + len(x), 1] += sign * x * (1 - pan)

    result = []
    for key in sorted(by_step):
        group = by_step[key]
        a = hit_pos(*key)
        b = hit_pos(key[0], key[1] + 1) if key[1] < 15 else key[0] * BAR
        limit = PEAK_ROOM * np.abs(target[a:b]).max()
        for n in group:
            add(n, 1)
        for _ in range(40):
            if np.abs(out[a:b]).max() <= limit:
                break
            loud = [n for n in group if n["level_db"] > LEVEL_RANGE[0]]
            if not loud:
                break
            n = max(loud, key=lambda n: np.abs(kit.note(n["voice"], n["level_db"], n.get("hold"))).max()
                    * (1 + abs(kit.voices[n["voice"]].get("pan", 0.0))))
            add(n, -1)
            n["level_db"] = round(n["level_db"] - 1.0, 1)
            add(n, 1)
        result.extend(group)
    return result


def note_levels(kit, source, target, bars=range(1, BARS + 1)):
    """The source pattern with a level per note for this kit; target is the stereo drum target."""
    return tame_peaks(kit, loop_levels(fit_levels(kit, source, target.mean(axis=1)), bars), target)


def cmd_notes(a):
    kit = Kit(a.kit)
    src = json.loads(Path(a.source).read_text())
    target, sr = sf.read(a.target)
    assert sr == SR, "target must be 44.1 kHz"
    source = source_notes(kit, src)
    if a.extra:  # strikes the pattern lacks; the fit leaves out those that do not help
        have = {(n["bar"], n["step"], n["voice"]) for n in source}
        extra = [dict(bar=n["bar"], step=n["step"], voice=n["voice"]) for n in json.loads(Path(a.extra).read_text())["strikes"]
                 if n["voice"] in kit.voices and (n["bar"], n["step"], n["voice"]) not in have]
        print(len(extra), "extra strikes offered")
        source = source + extra
    notes = note_levels(kit, source, target)
    for voice, v in kit.voices.items():  # the voice's gain becomes its usual note level
        mine = [n for n in notes if n["voice"] == voice]
        if mine:
            usual = round(float(np.median([n["level_db"] for n in mine])), 1)
            v["gain_db"] = round(v.get("gain_db", 0.0) + usual, 2)
            for n in mine:
                n["level_db"] = round(n["level_db"] - usual, 1)
    kit.save()
    notes = [dict(bar=n["bar"], step=n["step"], voice=n["voice"], level_db=n["level_db"],
                  **({"hold": n["hold"]} if "hold" in n else {})) for n in notes]
    doc = dict(track=src["track"], bar_samples=BAR,
               source="strikes of the M90 note list" + (" and of extra_strikes.json" if a.extra else "")
               + "; level_db is fitted for this kit, against the voice's usual level (its gain_db)",
               notes=notes)
    text = json.dumps(doc, indent=1)
    text = re.sub(r"\{\s+([^{}]+?)\s+\}", lambda m: "{" + re.sub(r"\s*\n\s*", " ", m.group(1)) + "}", text)
    Path(a.out).write_text(text + "\n")
    print(len(source), "notes in,", len(notes), "out")
    for voice in kit.voices:
        mine = np.array([n["level_db"] for n in notes if n["voice"] == voice])
        if len(mine):
            print("  %-9s %3d notes, levels %+.0f to %+.0f dB, median %+.1f" % (voice, len(mine), mine.min(), mine.max(), np.median(mine)))


# ---------- choosing a sample by how the whole layer then compares

DRUM_ONLY = tuple(range(1, 5)) + tuple(range(21, 29))  # bars without a pitched part
SHARED = {"low": {"lowglide": 0.0, "swoop": 8.5}, "ringa": {"ruff2": 0.0, "ruff3": 0.0}}  # same drum: shift offsets


def logmel(x):
    """tone.py's picture of a signal: 80 mel bands from 30 Hz to 11 kHz, 10 ms frames, dB."""
    import librosa
    spec = np.abs(librosa.stft(x, n_fft=2048, hop_length=441)) ** 2
    mel = librosa.filters.mel(sr=SR, n_fft=2048, n_mels=80, fmin=30, fmax=11000) @ spec
    return 10 * np.log10(mel + 1e-7)


class Context:
    """Scores a kit the way tone.py scores a mix, on the drum-only bars of the target."""

    def __init__(self, source, target, bars=DRUM_ONLY):
        self.bars = bars
        self.target = target  # stereo
        self.source = [n for n in source if n["bar"] in bars]
        mono = target.mean(axis=1)
        rms = np.sqrt(np.mean(np.concatenate([mono[(b - 1) * BAR:b * BAR] for b in bars]) ** 2))
        self.scale = 0.1 / rms
        self.want = self.picture(mono)

    def picture(self, x):
        full = np.maximum(logmel(x[:BARS * BAR] * self.scale), -50)
        return np.concatenate([full[:, int((b - 1) * BAR / 441):int(b * BAR / 441)] for b in self.bars], axis=1)

    def distance(self, kit):
        """Mean absolute dB difference after fitting every note's loudness for this kit."""
        kit._notes.clear()
        notes = note_levels(kit, self.source, self.target, self.bars)
        layer = kit.layer(notes, len(self.target)).mean(axis=1)
        return float(np.abs(self.picture(layer) - self.want).mean())


def source_notes(kit, src):
    out = []
    for n in src["notes"]:
        if n["voice"] in kit.voices:
            m = dict(bar=n["bar"], step=n["step"], voice=n["voice"])
            if kit.voices[n["voice"]].get("choke"):  # only the low drum head is cut by its next hit
                m["hold"] = round(n["gate"], 4)
            out.append(m)
    return out


def cmd_choose(a):
    """Per voice: try the matched candidates in the whole layer, keep the one with the smallest distance."""
    kit = Kit(a.kit)
    target, sr = sf.read(a.target)
    assert sr == SR, "target must be 44.1 kHz"
    ctx = Context(source_notes(kit, json.loads(Path(a.source).read_text())), target)
    orig, sr = sf.read(a.original)
    assert sr == SR, "original must be 44.1 kHz"
    classes = load_classes(a.classes)

    def share(voice):
        v = kit.voices[voice]
        level_voice(kit, orig, classes, voice)
        for other, offset in SHARED.get(voice, {}).items():
            kit.voices[other].update(bank=v["bank"], sample=v["sample"], shift_st=round(v["shift_st"] + offset, 2))
            level_voice(kit, orig, classes, other)

    matches = json.loads(Path(a.matches).read_text())
    best = ctx.distance(kit)
    print("start %.3f dB" % best, flush=True)
    for voice in a.voices:
        v = kit.voices[voice]
        keep = dict(v)
        rows = [None] + matches[voice][:a.top]
        for row in rows:
            for decay in ([None] if row is None else sorted({None, row["decay"]}, key=str)):
                if row is not None:
                    v.update(bank=row["bank"], sample=row["sample"], shift_st=row["shift_st"], offset_ms=row["lag_ms"])
                    v.pop("decay", None)
                    if decay:
                        v["decay"] = decay
                    share(voice)
                    d = ctx.distance(kit)
                else:
                    d = best
                mark = ""
                if d < best - 1e-9 or row is None:
                    best, keep, mark = d, dict(v), " *" if row is not None else " (current)"
                print("  %-8s %6.3f dB  %-18s %-20s %+6.2f st decay %s%s" % (
                    voice, d, v["bank"], v["sample"], v["shift_st"], v.get("decay"), mark), flush=True)
        v.clear()
        v.update(keep)
        share(voice)
        kit.save()
        print("%s -> %s %s, layer distance %.3f dB" % (voice, v["bank"], v["sample"], best), flush=True)


# ---------- one gain per sound


def band_rms(x, lo, hi, n):
    sos = signal.butter(4, [lo, min(hi, 10800)], btype="band", fs=SR, output="sos")
    return float(np.sqrt((signal.sosfiltfilt(sos, x)[:n] ** 2).mean()))


def hit_pair(kit, orig, voice, cls, hit, level_db=0.0):
    """(original, ours) mono cuts of one catalogued hit, 5 ms before the stroke to 120 ms after its end."""
    v = kit.voices[voice]
    length = int(max(0.3, hit["len"] + 0.12) * SR)
    pre = int(0.005 * SR)
    at = hit_pos(hit["bar"], hit["step"]) + int(round(v.get("delay", 0.0) * SR)) - pre
    o = orig[at:at + length].mean(axis=1).copy()
    x = kit.note(voice, level_db, hit["len"] if v.get("choke") else None)
    ours = np.zeros(length)
    k = pre + int(round(v.get("offset_ms", 0.0) / 1000 * SR))
    ours[k:k + len(x)] = x[:length - k]
    return o, ours, pre


def level_voice(kit, orig, classes, name):
    """Set a voice's gain so its first catalogued hit has the original's energy inside the sound's band."""
    v, c = kit.voices[name], classes[name]
    h = c["hits"][0]
    v["gain_db"] = 0.0
    kit._notes.clear()
    o, ours, pre = hit_pair(kit, orig, name, c, h)
    n = int(c.get("window", h["len"]) * SR) + pre
    lo, hi = h.get("lo", c["lo"]), h.get("hi", c["hi"])
    v["gain_db"] = round(20 * np.log10(band_rms(o, lo, hi, n) / (band_rms(ours, lo, hi, n) + 1e-12)), 2)
    kit._notes.clear()
    return h, lo, hi


def load_classes(path):
    return {c["name"]: c for c in json.loads(Path(path).read_text())["classes"]}


def cmd_level(a):
    """Each voice's gain from its first catalogued hit."""
    kit = Kit(a.kit)
    orig, sr = sf.read(a.original)
    assert sr == SR, "original must be 44.1 kHz"
    classes = load_classes(a.classes)
    for name, v in kit.voices.items():
        if "like" in v:
            continue
        h, lo, hi = level_voice(kit, orig, classes, name)
        print("  %-9s bar %2d step %2d, %5d-%5d Hz: %+6.2f dB" % (name, h["bar"], h["step"] + 1, lo, hi, v["gain_db"]))
    for name, v in kit.voices.items():
        if "like" in v:  # a voice without a catalogued hit plays as loud as the voice it copies
            v["gain_db"] = kit.voices[v["like"]]["gain_db"]
    kit.save()


# ---------- render and single hits

def cmd_render(a):
    kit = Kit(a.kit)
    notes = load_notes(a.notes)
    layer = kit.layer(notes, BARS * BAR + SR, set(a.only.split(",")) if a.only else None)
    print(len(notes), "notes, peak", round(float(np.abs(layer).max()), 3))
    sf.write(a.out, layer, SR, subtype="PCM_16")


def to_m4a(wav, keep_wav=True):
    wav = Path(wav)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "256k",
                    str(wav.with_suffix(".m4a"))], check=True, stdin=subprocess.DEVNULL)
    if not keep_wav:
        wav.unlink()


def cmd_hits(a):
    """Per sound: the original's catalogued hit, then ours at the same loudness, twice. Game audio."""
    kit = Kit(a.kit)
    orig, sr = sf.read(a.original)
    if sr != SR:
        orig = signal.resample_poly(orig, SR, sr, axis=0)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    classes = {c["name"]: c for c in json.loads(Path(a.classes).read_text())["classes"]}
    gap = np.zeros(int(0.35 * SR))
    for number, name in enumerate(kit.voices, 1):
        c, v = classes.get(name), kit.voices[name]
        if c is None:
            continue
        h = c["hits"][0]
        o, ours, pre = hit_pair(kit, orig, name, c, h)
        o[:pre // 2] *= np.linspace(0, 1, pre // 2)
        o[-441:] *= np.linspace(1, 0, 441)
        ours[-441:] *= np.linspace(1, 0, 441)
        n = int(h["len"] * SR) + pre
        ours *= band_rms(o, c["lo"], c["hi"], n) / (band_rms(ours, c["lo"], c["hi"], n) + 1e-12)
        seq = np.concatenate([o, gap, ours, gap, gap, o, gap, ours, gap])
        seq *= 0.7 / max(1e-9, np.abs(seq).max())
        wav = out / ("%02d_%s.wav" % (number, name))
        sf.write(wav, seq, SR, subtype="PCM_16")
        to_m4a(wav, keep_wav=False)
        print(wav.with_suffix(".m4a").name, "original bar %d step %d, then %s (%s) %+.2f st" % (
            h["bar"], h["step"] + 1, v["sample"], v["bank"], v["shift_st"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("match")
    p.add_argument("templates"), p.add_argument("kit"), p.add_argument("out"), p.add_argument("sounds", nargs="*")
    p = sub.add_parser("notes")
    p.add_argument("source"), p.add_argument("kit"), p.add_argument("target"), p.add_argument("out")
    p.add_argument("--extra", help="JSON with more strikes to offer to the fit (t1_sample_onsets.py candidates)")
    p = sub.add_parser("check")
    p.add_argument("templates"), p.add_argument("kit")
    p = sub.add_parser("choose")
    p.add_argument("matches"), p.add_argument("source"), p.add_argument("kit"), p.add_argument("target")
    p.add_argument("original"), p.add_argument("classes")
    p.add_argument("voices", nargs="+"), p.add_argument("--top", type=int, default=12)
    p = sub.add_parser("level")
    p.add_argument("original"), p.add_argument("classes"), p.add_argument("kit")
    p = sub.add_parser("render")
    p.add_argument("kit"), p.add_argument("notes"), p.add_argument("out"), p.add_argument("--only")
    p = sub.add_parser("hits")
    p.add_argument("original"), p.add_argument("classes"), p.add_argument("kit"), p.add_argument("out")
    a = ap.parse_args()
    dict(match=cmd_match, notes=cmd_notes, choose=cmd_choose, level=cmd_level, check=cmd_check, render=cmd_render, hits=cmd_hits)[a.cmd](a)


if __name__ == "__main__":
    main()
