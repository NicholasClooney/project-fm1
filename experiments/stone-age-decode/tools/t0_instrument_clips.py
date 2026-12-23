"""Cut the t0 instrument listening clips: original, Demucs stem and band-limited.

Every clip holds game audio (cut from the original or from a stem of it), so the
output folder must stay outside Git. See docs/research/t0-instrument-split.md.

    python -I tools/t0_instrument_clips.py ORIGINAL.wav STEMS_DIR OUT_DIR

STEMS_DIR is the folder Demucs wrote for the track with the htdemucs_6s model
(drums.wav, bass.wav, other.wav, vocals.wav, guitar.wav, piano.wav).
Writes wav, m4a (afconvert, AAC 256 kbps), index.md and index.html.
"""
import html
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

SR = 44100
BAR = 107980  # samples per bar, 98.02 BPM
FADE = int(0.01 * SR)

# (file name, instrument, source, first bar, end bar, band in Hz or None, description)
# Bars are positions on the bar line: 5, 9 means bars 5 to 8. source "hits" is special.
CLIPS = [
    ("01_flute_lead_original", "1 flute-like lead", "original", 5, 9, None,
     "Bars 5 to 8: the lead's first phrase over the drum loop."),
    ("01_flute_lead_isolated", "1 flute-like lead", "other", 5, 9, None,
     "Same bars, Demucs 'other' stem: the lead almost alone."),
    ("02_struck_mallet_original", "2 struck mallet", "original", 13, 15, None,
     "Bars 13 to 14: the melody C6 Bb5 G5 F5 E5 C5 over plucked notes and drums."),
    ("02_struck_mallet_isolated", "2 struck mallet", "other", 13, 17, None,
     "Bars 13 to 16, Demucs 'other' stem: the pulsing pure-tone melody, some plucked notes leak in."),
    ("02_struck_mallet_bars25-26_original", "2 struck mallet", "original", 25, 27, None,
     "Bars 25 to 26: held Eb6, then C6 Bb5 down to a long C5, with the whoops on top."),
    ("02_struck_mallet_bars25-26_isolated", "2 struck mallet", "other", 25, 27.2, None,
     "Same line, Demucs 'other' stem."),
    ("03_plucked_string_original", "3 plucked string", "original", 14, 15, None,
     "Bar 14: the melody rests after beat 1, so the eighth-note plucked pattern is clearest."),
    ("03_plucked_string_isolated", "3 plucked string", "guitar", 13, 17, None,
     "Bars 13 to 16, Demucs 'guitar' stem: Bb3 C4 F4 E4 C4 ... in straight eighths."),
    ("04_low_drum_bass_original", "4 low tuned drum (bass line)", "original", 1, 3, None,
     "Bars 1 to 2: the loop alone; the low line is B1 G1 Bb1 F1 D2."),
    ("04_low_drum_bass_isolated", "4 low tuned drum (bass line)", "bass", 1, 3, None,
     "Same bars, Demucs 'bass' stem."),
    ("04_low_drum_bass_bandlimited", "4 low tuned drum (bass line)", "original", 1, 3, (30, 180),
     "Same bars of the original below 180 Hz. Needs headphones or big speakers."),
    ("05_vocal_like_whoops_original", "5 vocal-like whoops", "original", 21, 23, None,
     "Bars 21 to 22: single whoops in bar 21, a chattering group in bar 22."),
    ("05_vocal_like_whoops_isolated", "5 vocal-like whoops", "vocals", 21, 25, None,
     "Bars 21 to 24, Demucs 'vocals' stem: the whoops alone, two-bar pattern played twice."),
    ("05_vocal_like_whoops_bandlimited", "5 vocal-like whoops", "original", 21, 23, (650, 4500),
     "Bars 21 to 22 of the original, 650 Hz to 4.5 kHz only."),
    ("06_hand_drums_original", "6 hand drum loop", "original", 3, 5, None,
     "Bars 3 to 4: the 16-hit loop that runs under the whole track."),
    ("06_hand_drums_isolated", "6 hand drum loop", "drums", 1, 3, None,
     "Bars 1 to 2, Demucs 'drums' stem: the loop without the low line."),
    ("06_hand_drums_hits_one_by_one", "6 hand drum loop", "hits", 1, 2, None,
     "The 16 hits of bar 1 from the original, in order, with a gap after each."),
    ("07_shaker_original", "7 shaker", "original", 17, 19, None,
     "Bars 17 to 18: the shaker on every eighth, louder on beats 2.5 and 4.5."),
    ("07_shaker_bandlimited", "7 shaker", "original", 17, 19, (5000, None),
     "Same bars of the original above 5 kHz."),
    ("07_shaker_absent_bandlimited_bars1-2", "7 shaker", "original", 1, 3, (5000, None),
     "Bars 1 to 2 above 5 kHz for comparison: no shaker yet."),
    ("08_rattle_bursts_original", "8 rattle bursts", "original", 23, 25, None,
     "Bars 23 to 24: noisy bursts on beats 2.5 and 4.5 among the whoops."),
    ("08_rattle_bursts_isolated", "8 rattle bursts", "drums", 21, 25, None,
     "Bars 21 to 24, Demucs 'drums' stem: section C percussion without the whoops."),
    ("09_metal_ping_original", "9 metal ping", "original", 1.75, 3, None,
     "End of bar 1 through bar 2: a quiet high ping on beat 4.5 of each bar."),
    ("09_metal_ping_bandlimited", "9 metal ping", "original", 1, 5, (2900, 9000),
     "Bars 1 to 4 of the original, 2.9 to 9 kHz: four pings at 3.1, 5.5 and 8.6 kHz."),
    ("10_held_c_chord_original", "10 held C tone", "original", 12.4, 13, None,
     "Bar 12 from beat 2.6: a soft held C under the end of the lead phrase."),
    ("10_held_c_chord_isolated", "10 held C tone", "other", 12.4, 13, None,
     "Same place, Demucs 'other' stem."),
]

# Start of each of bar 1's 16 hits, in bars (swung 16ths, from onset detection).
BAR1_HITS = [1.000, 1.072, 1.130, 1.204, 1.252, 1.322, 1.383, 1.454,
             1.507, 1.578, 1.629, 1.699, 1.755, 1.826, 1.869, 1.955]


def cut(x, first, end):
    seg = x[int(round((first - 1) * BAR)):int(round((end - 1) * BAR))].copy()
    ramp = np.linspace(0.0, 1.0, FADE)[:, None]
    seg[:FADE] *= ramp
    seg[-FADE:] *= ramp[::-1]
    return seg


def band(x, lo_hi):
    lo, hi = lo_hi
    if hi is None:
        sos = butter(6, lo, "hp", fs=SR, output="sos")
    else:
        sos = butter(6, [lo, hi], "bp", fs=SR, output="sos")
    return sosfiltfilt(sos, x, axis=0)


def hits(x):
    gap = np.zeros((int(0.35 * SR), x.shape[1]))
    edges = BAR1_HITS + [2.0]
    parts = []
    for first, end in zip(edges, edges[1:]):
        parts += [cut(x, first, end), gap]
    return np.vstack(parts)


def normalise(x, peak_db=-3.0):
    peak = np.abs(x).max()
    return x if peak == 0 else x * (10 ** (peak_db / 20) / peak)


def seconds(bar):
    return (bar - 1) * BAR / SR


def to_m4a(wav, m4a):
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "256000", str(wav), str(m4a)], check=True)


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

    rows = []
    for name, instrument, source, first, end, lo_hi, text in CLIPS:
        if source == "hits":
            clip, kind = hits(load("original")), "original, cut up"
        else:
            data = load(source)
            if lo_hi:
                data = band(data, lo_hi)
            clip = cut(data, first, end)
            kind = "original" if source == "original" else f"Demucs '{source}' stem"
            if lo_hi:
                kind += ", " + (f"above {lo_hi[0]} Hz" if lo_hi[1] is None else f"{lo_hi[0]} to {lo_hi[1]} Hz")
        if source != "original" or lo_hi:
            clip = normalise(clip)  # stems and band-limited cuts are quiet
        wav = out / f"{name}.wav"
        sf.write(wav, clip, SR, subtype="PCM_16")
        convert(wav, out / f"{name}.m4a")
        where = f"{first:g} to {end:g} ({seconds(first):.1f} to {seconds(end):.1f} s)"
        rows.append((name, instrument, where, kind, text))

    note = ("Bars are positions on the bar line (5 to 9 means bars 5 to 8). Stem and "
            "band-limited clips are raised to a -3 dB peak; clips of the original keep "
            "their level. All clips hold game audio: keep them local.")
    md = ["# t0 instrument split: listening clips", "", note, "",
          "| Clip (wav and m4a) | Instrument | Bar line, time | Source | What to listen for |",
          "|---|---|---|---|---|"]
    md += [f"| `{n}` | {i} | {w} | {k} | {t} |" for n, i, w, k, t in rows]
    (out / "index.md").write_text("\n".join(md) + "\n")

    cells = "\n".join(
        f"<tr><td>{html.escape(i)}</td><td><code>{html.escape(n)}</code><br>"
        f"<audio controls preload='none' src='{html.escape(n)}.m4a'></audio></td>"
        f"<td>{html.escape(w)}</td><td>{html.escape(k)}</td><td>{html.escape(t)}</td></tr>"
        for n, i, w, k, t in rows)
    (out / "index.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>t0 instrument split</title>"
        "<style>body{font:15px system-ui;margin:2em}table{border-collapse:collapse}"
        "td,th{border:1px solid #ccc;padding:6px 10px;vertical-align:top}</style>"
        f"<h1>t0 instrument split: listening clips</h1><p>{html.escape(note)}</p>"
        "<table><tr><th>Instrument</th><th>Clip</th><th>Bar line, time</th><th>Source</th>"
        f"<th>What to listen for</th></tr>\n{cells}\n</table>\n")
    print(f"{len(rows)} clips written to {out}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
