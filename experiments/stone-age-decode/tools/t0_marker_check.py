"""Cut the t0 marker-check listening snippets and a rough FM sketch of the whoops.

For the user's 8 ear markers of 2026-12-23 and the spots found beside them.
Every snippet except the synth-alone one holds game audio, so the output folder
must stay outside Git. See docs/research/t0-instrument-split.md.

    python -I tools/t0_marker_check.py ORIGINAL.wav STEMS_DIR OUT_DIR

ORIGINAL.wav is the lossless t0 resampled to 44.1 kHz; STEMS_DIR is the Demucs
htdemucs_6s folder for it. Writes m4a (afconvert, AAC 256 kbps) and index.md.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

SR = 44100
BAR = 107980 / SR  # seconds per bar, 98.02 BPM
FADE = int(0.01 * SR)
ALL_STEMS = ["drums", "bass", "other", "vocals", "guitar", "piano"]

# (event time s, slug, start s, end s, source, band Hz or None, marker, question)
# source: "original", a stem name, "synth" (whoop sketch alone) or "synth_mix"
# (the stems without vocals plus the sketch).
SNIPPETS = [
    (5.22, "shaker_entry", 4.2, 8.2, "original", None, "marker 3",
     "Shaker: first soft stroke at 5.22 s (bar 3, beat 1.5), first loud one at 5.84 s. Is this where you hear it start?"),
    (5.22, "shaker_entry_above_6k", 4.2, 8.2, "original", (6000, None), "marker 3",
     "Same seconds above 6 kHz: nothing before 5.22 s except drum ticks and the triangle."),
    (7.67, "bar3_then_bar4_drum_fill", 4.9, 9.8, "original", None, "marker 4",
     "Bar 3 then bar 4. Bar 4 adds strokes at 7.67, 7.96, 8.57 and 9.65 s that measure as the same slap drum as beat 4.5 of every bar, plus two extra deep-drum hits. Same hand drum playing a fill, or another drum?"),
    (7.67, "bar3_then_bar4_drum_fill_drums_only", 4.9, 9.8, "drums", None, "marker 4",
     "Same bars, Demucs drums stem."),
    (9.79, "marker5_flute_enters", 8.7, 12.7, "original", None, "marker 5",
     "A drum pickup at 9.65 s, then the flute-like lead starts at 9.79 s (bar 5). Is the lead what marker 5 means?"),
    (28.16, "held_c_flute_last_note_or_new", 26.7, 30.2, "original", None, "new",
     "At 28.16 s the lead's E5 stops and a steady C5 starts with no gap, held until 29.27 s. Is it the flute's last note or another instrument?"),
    (28.16, "held_c_flute_last_note_or_new_isolated", 26.7, 30.2, "other", None, "new",
     "Same seconds, Demucs 'other' stem."),
    (29.38, "marker6_mallet_enters", 28.4, 33.0, "original", None, "marker 6",
     "The struck melody (C6 at 29.38 s, bar 13) and the plucked string start together. Is the struck melody what marker 6 means?"),
    (29.38, "marker6_mallet_enters_isolated", 28.4, 33.0, "other", None, "marker 6",
     "Same seconds, Demucs 'other' stem: the struck melody without most of the plucked notes."),
    (29.38, "shaker_adds_on_beat_strokes_above_6k", 27.0, 32.0, "original", (6000, None), "new",
     "Above 6 kHz across the bar 12 to 13 line. From 29.38 s there is a stroke on every beat as well as between the beats. Same shaker playing more, or a second high sound?"),
    (48.97, "deep_drum_gets_busier_below_180", 46.5, 51.5, "original", (30, 180), "new",
     "Below 180 Hz across the bar 20 to 21 line (needs headphones). From 48.97 s the deep drum adds B1 hits between its usual notes, until bar 27. Same drum, or a new low part?"),
    (48.97, "rattle_or_same_shaker_above_4k5", 46.5, 51.5, "original", (4500, None), "new",
     "Above 4.5 kHz across the same line. The earlier list had 'rattle bursts' from bar 21; they measure as the same shaker accents, 3 dB louder. Do you hear anything new up here?"),
    (61.22, "long_triangle_bar26", 60.2, 64.2, "original", None, "new",
     "A steady tone near 3.1 kHz through all of bar 26 (61.2 to 63.6 s). Do you hear a long high ring, and is it the triangle or part of the mallet's long note?"),
    (61.22, "long_triangle_bar26_2k9_to_9k", 60.2, 64.2, "original", (2900, 9000), "new",
     "Same seconds, 2.9 to 9 kHz."),
    (48.97, "vocal_original", 48.0, 54.0, "original", None, "marker 8",
     "The whoops from 48.97 s (bar 21): single calls, then the chattering group in bar 22."),
    (48.97, "vocal_isolated", 48.0, 54.0, "vocals", None, "marker 8",
     "Same seconds, Demucs vocals stem."),
    (48.97, "vocal_rough_fm_sketch_alone", 48.0, 54.0, "synth", None, "marker 8",
     "Rough sketch, no game audio: one FM tone per call with the measured pitch arch. Is this close enough to be worth doing?"),
    (48.97, "vocal_rough_fm_sketch_in_mix", 48.0, 54.0, "synth_mix", None, "marker 8",
     "The sketch in place of the vocals stem, over the other stems."),
]

# The 25 calls of bars 21 to 22, measured on the Demucs vocals stem:
# (start s from bar 21, length s, start Hz, peak Hz, end Hz, peak position 0..1, level dB).
# Bars 23 to 28 repeat these two bars.
WHOOPS = [
    (0.03, 0.163, 810, 840, 836, 0.88, -27), (0.27, 0.226, 838, 900, 792, 0.41, -26),
    (0.57, 0.235, 760, 944, 944, 0.99, -23), (0.85, 0.418, 776, 930, 930, 0.99, -25),
    (1.28, 0.075, 852, 872, 872, 0.96, -40), (1.36, 0.502, 874, 890, 752, 0.07, -23),
    (1.87, 0.212, 732, 888, 844, 0.78, -24), (2.11, 0.061, 818, 818, 800, 0.00, -30),
    (2.21, 0.282, 764, 848, 614, 0.40, -23), (2.50, 0.058, 624, 628, 622, 0.60, -35),
    (2.56, 0.078, 854, 854, 796, 0.00, -36), (2.73, 0.093, 942, 944, 928, 0.09, -29),
    (2.85, 0.064, 624, 650, 622, 0.45, -31), (3.03, 0.221, 628, 750, 748, 0.97, -26),
    (3.31, 0.270, 782, 910, 890, 0.87, -24), (3.58, 0.110, 800, 864, 852, 0.76, -25),
    (3.74, 0.090, 696, 702, 698, 0.87, -26), (3.83, 0.070, 836, 866, 820, 0.79, -30),
    (3.91, 0.116, 820, 884, 838, 0.60, -31), (4.05, 0.055, 860, 918, 918, 0.84, -24),
    (4.11, 0.055, 820, 820, 808, 0.00, -24), (4.28, 0.110, 870, 936, 936, 0.97, -28),
    (4.44, 0.078, 934, 938, 926, 0.78, -28), (4.52, 0.328, 808, 932, 796, 0.42, -22),
    (4.89, 0.200, 788, 870, 870, 0.97, -25),
]
FM_INDEX = 1.3  # one modulator at the carrier's pitch: 2nd partial about -3 dB, 3rd about -12 dB


def whoop(length, f_start, f_peak, f_end, peak_at, level_db):
    """One call: a two-operator FM tone whose pitch rises to f_peak and falls back."""
    n = int(round(length * SR))
    pos = np.arange(n) / max(n - 1, 1)
    up = pos <= peak_at
    glide = np.empty(n)
    glide[up] = f_start + (f_peak - f_start) * 0.5 * (1 - np.cos(np.pi * pos[up] / max(peak_at, 1e-6)))
    glide[~up] = f_peak + (f_end - f_peak) * 0.5 * (1 - np.cos(np.pi * (pos[~up] - peak_at) / max(1 - peak_at, 1e-6)))
    phase = 2 * np.pi * np.cumsum(glide) / SR
    attack, release = min(int(0.015 * SR), n // 2), min(int(0.03 * SR), n // 2)
    env = np.ones(n)
    env[:attack] = 0.5 * (1 - np.cos(np.pi * np.arange(attack) / attack))
    env[n - release:] = 0.5 * (1 + np.cos(np.pi * np.arange(release) / release))
    return 10 ** (level_db / 20) * env * np.sin(phase + FM_INDEX * env * np.sin(phase))


def whoop_track(total_seconds):
    """The two-bar call pattern from bar 21 to the end of bar 28, silence elsewhere."""
    out = np.zeros(int(round(total_seconds * SR)))
    for repeat in range(4):
        for start, *call in WHOOPS:
            at = int(round(((20 + 2 * repeat) * BAR + start) * SR))
            tone = whoop(*call)[:max(len(out) - at, 0)]
            out[at:at + len(tone)] += tone
    return np.column_stack([out, out])


def band(x, lo_hi):
    lo, hi = lo_hi
    if hi is None:
        sos = butter(6, lo, "hp", fs=SR, output="sos")
    else:
        sos = butter(6, [lo, hi], "bp", fs=SR, output="sos")
    return sosfiltfilt(sos, x, axis=0)


def cut(x, start, end):
    seg = x[int(round(start * SR)):int(round(end * SR))].copy()
    ramp = np.linspace(0.0, 1.0, FADE)[:, None]
    seg[:FADE] *= ramp
    seg[-FADE:] *= ramp[::-1]
    return seg


def normalise(x, peak_db=-3.0):
    peak = np.abs(x).max()
    return x if peak == 0 else x * (10 ** (peak_db / 20) / peak)


def stamp(seconds):
    return f"{int(seconds // 60)}m{seconds % 60:04.1f}s"


def bar_beat(seconds):
    bars = seconds / BAR
    return f"bar {int(bars) + 1}, beat {1 + (bars % 1) * 4:.1f}"


def to_m4a(wav, m4a):
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "256000", str(wav), str(m4a)], check=True)
    Path(wav).unlink()


def main(original, stems_dir, out_dir, convert=to_m4a):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cache = {}

    def load(name):
        if name not in cache:
            path = original if name == "original" else Path(stems_dir) / f"{name}.wav"
            data, sr = sf.read(path, always_2d=True)
            if sr != SR:
                raise SystemExit(f"{path}: expected {SR} Hz, got {sr}")
            cache[name] = data
        return cache[name]

    def source(name):
        if name == "synth":
            return whoop_track(len(load("original")) / SR)
        if name == "synth_mix":
            vocals = load("vocals")
            sketch = whoop_track(len(vocals) / SR)
            section = slice(int(20 * BAR * SR), int(28 * BAR * SR))
            sketch *= np.sqrt(np.mean(vocals[section] ** 2) / np.mean(sketch[section] ** 2))
            return sum(load(s) for s in ALL_STEMS if s != "vocals") + sketch
        return load(name)

    rows = []
    for event, slug, start, end, name, lo_hi, marker, question in SNIPPETS:
        data = source(name)
        if lo_hi:
            data = band(data, lo_hi)
        clip = cut(data, start, end)
        if name != "original" or lo_hi:
            clip = normalise(clip)  # stems, band-limited cuts and the sketch are quiet
        stem = f"{stamp(event)}_{slug}"
        wav = out / f"{stem}.wav"
        sf.write(wav, clip, SR, subtype="PCM_16")
        convert(wav, out / f"{stem}.m4a")
        rows.append((stamp(event), bar_beat(event), marker, question, f"{stem}.m4a", f"{start:.1f} to {end:.1f} s"))

    md = ["# t0 marker check: listening snippets", "",
          "Spots where the measurement is unsure or differs from the 8 ear markers of 2026-12-23. "
          "The timestamp is where the thing in question happens; each snippet starts about a second earlier. "
          "Stem, band-limited and sketch snippets are raised to a -3 dB peak. "
          "All but `vocal_rough_fm_sketch_alone` hold game audio: keep them local.", "",
          "| Timestamp | Bar | Marker | Question | File | Snippet covers |",
          "|---|---|---|---|---|---|"]
    md += [f"| {t} | {b} | {m} | {q} | `{f}` | {c} |" for t, b, m, q, f, c in rows]
    (out / "index.md").write_text("\n".join(md) + "\n")
    print(f"{len(rows)} snippets written to {out}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
