#!/usr/bin/env python3
"""Mark every place in a recording where a new sound seems to enter.

The agent goes first; the user only confirms each mark on the listening-queue page.

Method (spectral novelty per band): the spectrum is cut into third-octave bands. Each
moment is compared with the few earlier moments that sound most like it; a band that is
clearly louder than in all of them is new there. New bands close together become one
mark, and new pitches right after a mark, near its bands, are folded into it. A repeat
of something already heard finds its earlier self and is not marked.

    scratch/venv/bin/python -I tools/entrances.py sabgm_t0.wav --track t0 --bar-seconds 2.4485

Writes scratch/queue/entrances/<track>/: entrances.json, the track and two clips per
mark (the moment in the mix, and only the bands that were new). Game audio: never in Git.
"""
import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "scratch" / "queue"
SETTINGS = {
    "n_fft": 2048, "hop": 256, "f_min": 35.0, "bands_per_octave": 3,
    "smooth_frames": 5, "step_frames": 4,  # one moment is about 60 ms, taken every 46 ms
    "floor_db": 50.0,       # bands this far under the loudest band level are silence
    "neighbours": 5,        # earlier moments a moment is compared with
    "margin_db": 3.0,       # a band is new when this far over all of them
    "guard_seconds": 0.5,   # a moment is not compared with the half second before it
    "merge_seconds": 0.6,   # new bands this close together are one mark
    "min_strength": 16.0,   # summed dB over the margin, across bands
    "follow_seconds": 1.5,  # new pitches this soon after a mark, near its bands, belong to it
    "follow_bands": 1,
    "clip_before": 0.6, "clip_after": 2.4,
}


def read_wav(path):
    """Mono float samples in -1..1 and the sample rate. 8-bit and 16-bit PCM."""
    with wave.open(str(path)) as wav:
        rate, width, channels = wav.getframerate(), wav.getsampwidth(), wav.getnchannels()
        raw = wav.readframes(wav.getnframes())
    if width == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    elif width == 2:
        samples = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    else:
        raise ValueError(f"{path}: {8 * width}-bit wav is not supported")
    return samples.reshape(-1, channels).mean(axis=1), rate


def write_wav(path, samples, rate):
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    data = np.clip(samples / max(peak, 1e-9) * 0.9 if peak > 1.0 else samples, -1.0, 1.0)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes((data * 32767.0).astype("<i2").tobytes())


def band_edges(rate, settings):
    edges = [settings["f_min"]]
    step = 2.0 ** (1.0 / settings["bands_per_octave"])
    while edges[-1] * step < rate / 2.0:
        edges.append(edges[-1] * step)
    edges.append(rate / 2.0)
    return np.array(edges)


def band_levels(samples, rate, settings):
    """Level in dB per frame and band, and the band edges in Hz."""
    n_fft, hop = settings["n_fft"], settings["hop"]
    padded = np.concatenate([np.zeros(n_fft // 2), samples, np.zeros(n_fft)])
    count = 1 + (len(samples)) // hop
    window = np.hanning(n_fft)
    index = np.arange(n_fft)[None, :] + hop * np.arange(count)[:, None]
    power = np.abs(np.fft.rfft(padded[index] * window, axis=1)) ** 2
    freqs = np.fft.rfftfreq(n_fft, 1.0 / rate)
    edges = band_edges(rate, settings)
    bands = np.stack([power[:, (freqs >= lo) & (freqs < hi)].sum(axis=1)
                      for lo, hi in zip(edges[:-1], edges[1:])], axis=1)
    return 10.0 * np.log10(bands + 1e-12), edges


def novelty_per_band(levels, settings, frame):
    """How far each band is over the most similar earlier moments.

    Each moment is compared with the few earlier moments whose spectrum is closest to
    it (the same drum stroke one bar back, say). What is louder than in all of them,
    by more than the margin, is new. The very beginning has nothing earlier, so all
    of it is new.
    """
    floor = float(levels.max()) - settings["floor_db"]
    levels = np.maximum(levels, floor)
    guard = max(1, round(settings["guard_seconds"] / frame))
    novelty = np.zeros_like(levels)
    for t in range(len(levels)):
        if t - guard <= 0:
            novelty[t] = np.maximum(0.0, levels[t] - floor - settings["margin_db"])
            continue
        earlier = levels[:t - guard]
        distance = np.abs(earlier - levels[t]).sum(axis=1)
        k = min(settings["neighbours"], len(distance))
        nearest = np.argpartition(distance, k - 1)[:k]
        novelty[t] = np.maximum(0.0, levels[t] - earlier[nearest] - settings["margin_db"]).min(axis=0)
    return novelty


def detect(samples, rate, settings=None):
    """Entrance candidates: seconds, strength, and the bands (lo, hi in Hz) that were new."""
    settings = {**SETTINGS, **(settings or {})}
    levels, edges = band_levels(samples, rate, settings)
    kernel = np.ones(settings["smooth_frames"]) / settings["smooth_frames"]
    levels = np.apply_along_axis(lambda column: np.convolve(column, kernel, "same"), 0, levels)
    levels = levels[::settings["step_frames"]]
    frame = settings["hop"] * settings["step_frames"] / rate
    novelty = novelty_per_band(levels, settings, frame)
    active = np.flatnonzero(novelty.sum(axis=1) > 0)
    regions = []
    gap = settings["merge_seconds"] / frame
    for index in active:
        if regions and index - regions[-1][0] <= gap:  # measured from the start: no chaining
            regions[-1][1] = index
        else:
            regions.append([index, index])
    found = []
    last_new = np.full(novelty.shape[1], -np.inf)  # when each band was last new
    reach = settings["follow_bands"]
    for start, end in regions:
        per_band = novelty[start:end + 1].max(axis=0)
        strength = float(per_band.sum())
        if strength < settings["min_strength"]:
            continue
        total = novelty[start:end + 1].sum(axis=1)
        # a soft pickup must not date the mark: take the first moment at half the peak
        seconds = (start + int(np.argmax(total >= 0.5 * total.max()))) * frame
        new_bands = np.flatnonzero(per_band >= max(1.0, 0.15 * per_band.max()))
        recent = np.array([seconds - last_new[max(0, k - reach):k + reach + 1].max() <= settings["follow_seconds"]
                           for k in range(len(per_band))])
        last_new[new_bands] = seconds
        mark = {"seconds": round(seconds, 3), "strength": round(strength, 1),
                "bands": [(float(edges[k]), float(edges[k + 1])) for k in new_bands]}
        if found and per_band[recent].sum() >= 0.5 * strength:  # the same sound going on, on a new pitch
            found[-1].append(mark)
        else:
            found.append([mark])
    # A soft pickup must not hide the entrance after it: a group is marked at its first strong member.
    marks = []
    for group in found:
        loudest = max(member["strength"] for member in group)
        first = next(member for member in group if member["strength"] >= 0.5 * loudest)
        marks.append({**first, "folded": len(group) - 1})
    return marks


def merge_ranges(bands):
    merged = []
    for lo, hi in sorted(bands):
        if merged and lo <= merged[-1][1] * 1.001:
            merged[-1][1] = hi
        else:
            merged.append([lo, hi])
    return merged


def hertz(value):
    return f"{value / 1000:.1f} kHz" if value >= 1000 else f"{value:.0f} Hz"


def band_filter(samples, rate, ranges):
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(len(samples), 1.0 / rate)
    keep = np.zeros(len(freqs), dtype=bool)
    for lo, hi in ranges:
        keep |= (freqs >= lo) & (freqs < hi)
    out = np.fft.irfft(spectrum * keep, n=len(samples))
    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    return out * (0.5 / peak) if peak > 0 else out  # the new part alone is often very quiet


def build(wav_path, track, data_dir=DEFAULT_DATA, *, bar_seconds=None, mission="", owner="", settings=None):
    """Detect entrances in one recording and write its clips and entrances.json."""
    settings = {**SETTINGS, **(settings or {})}
    samples, rate = read_wav(wav_path)
    out = Path(data_dir) / "entrances" / track
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("e*_*.wav"):
        old.unlink()
    write_wav(out / "track.wav", samples, rate)
    entrances = []
    for number, found in enumerate(detect(samples, rate, settings), 1):
        ranges = merge_ranges(found["bands"])
        start = max(0, int((found["seconds"] - settings["clip_before"]) * rate))
        stop = min(len(samples), int((found["seconds"] + settings["clip_after"]) * rate))
        entrance_id = f"e{number:02d}"
        write_wav(out / f"{entrance_id}_mix.wav", samples[start:stop], rate)
        write_wav(out / f"{entrance_id}_band.wav", band_filter(samples[start:stop], rate, ranges), rate)
        entrances.append({
            "id": entrance_id, "number": number, "seconds": found["seconds"],
            "bar": int(found["seconds"] // bar_seconds) + 1 if bar_seconds else None,
            "strength": found["strength"], "folded": found["folded"],
            "bands": [f"{hertz(lo)} to {hertz(hi)}" for lo, hi in ranges],
            "clip": f"{entrance_id}_mix.wav", "band_clip": f"{entrance_id}_band.wav",
        })
    result = {"track": track, "mission": mission, "owner": owner, "duration": round(len(samples) / rate, 3),
              "audio": "track.wav", "bar_seconds": bar_seconds, "settings": settings, "entrances": entrances}
    (out / "entrances.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


def compare(entrances, truth, tolerance=0.5):
    """Match detected times against known entrance times. Returns (rows, extra marks)."""
    times = [e["seconds"] for e in entrances]
    used, rows = set(), []
    for label, seconds in truth:
        near = [(abs(t - seconds), i) for i, t in enumerate(times) if abs(t - seconds) <= tolerance]
        best = min(near)[1] if near else None
        if best is not None:
            used.add(best)
        rows.append({"label": label, "seconds": seconds, "found": None if best is None else times[best]})
    return rows, [t for i, t in enumerate(times) if i not in used]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("wav")
    parser.add_argument("--track", required=True, help="track id, for example t0")
    parser.add_argument("--bar-seconds", type=float, help="length of one bar, to show bar numbers")
    parser.add_argument("--mission", default="")
    parser.add_argument("--owner", default="", help="agent to tell when a verdict arrives (optional)")
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--truth", help="text file with 'seconds label' lines to compare against")
    args = parser.parse_args(argv)
    result = build(args.wav, args.track, args.data, bar_seconds=args.bar_seconds,
                   mission=args.mission, owner=args.owner)
    for e in result["entrances"]:
        print(f"{e['id']} {e['seconds']:7.2f} s  strength {e['strength']:6.1f}  +{e['folded']} notes  {', '.join(e['bands'])}")
    if args.truth:
        truth = []
        for line in Path(args.truth).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                seconds, _, label = line.strip().partition(" ")
                truth.append((label, float(seconds)))
        rows, extra = compare(result["entrances"], truth)
        for row in rows:
            print(f"truth {row['seconds']:7.2f} s {row['label']}: " + ("missed" if row["found"] is None else f"found at {row['found']:.2f} s"))
        print(f"{sum(r['found'] is not None for r in rows)} of {len(rows)} found, {len(extra)} extra marks: {extra}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
