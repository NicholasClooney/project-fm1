"""Run uv run --no-project --with numpy python tools/rank_ambient.py ../../scratch/eve
after decoding each WEM with vgmstream-cli -i -o FILE.wav FILE.wem.
Lower ranks suggest ambient listening candidates, pending review by ear.
"""

import sys
import wave
from pathlib import Path

import numpy as np


def measure(path):
    with wave.open(str(path)) as audio:
        if audio.getsampwidth() != 2:
            raise ValueError(f"Expected 16-bit PCM in {path}")
        rate = audio.getframerate()
        duration = audio.getnframes() / rate
        if duration < 120:
            return None
        hop = round(rate / 50)
        width = hop * audio.getnchannels()
        blocks = []
        while data := audio.readframes(hop * 500):
            samples = np.frombuffer(data, dtype="<i2").astype(np.float32)
            frames = samples[:samples.size // width * width].reshape(-1, width)
            blocks.append(np.mean(frames ** 2, axis=1))

    power = np.concatenate(blocks)
    floor = max(1, np.percentile(power, 95) * 1e-4)
    if power.max() <= floor:
        return None
    db = 10 * np.log10(power + floor)
    # Count distinct attacks above 3 dB in 40 ms, grouping adjacent rises.
    rise = np.maximum(db[2:] - db[:-2], 0)
    hits = np.flatnonzero(rise > 3)
    density = np.count_nonzero(np.diff(hits, prepend=-10) >= 5) / duration
    seconds = power[:power.size // 50 * 50].reshape(-1, 50).mean(axis=1)
    variation = np.abs(np.diff(10 * np.log10(seconds + floor))).mean()

    # Peak normalized onset autocorrelation across 60–180 BPM.
    onset = rise - rise.mean()
    energy = np.sum(onset ** 2)
    confidence = 0
    if energy:
        for lag in range(17, 51):
            correlation = np.sum(onset[lag:] * onset[:-lag]) / energy
            confidence = max(confidence, correlation)
    return duration, density, variation, confidence


def shortlist(folder):
    rows = [(p, m) for p in sorted(folder.glob("*.wav")) if (m := measure(p))]
    if not rows:
        raise SystemExit("No non-silent WAVs of at least two minutes")
    # Equal weight per metric, with identical ranks for ties.
    metrics = np.array([m[1:] for _, m in rows])
    scores = sum(np.searchsorted(np.sort(col), col) for col in metrics.T)
    lines = ["# Listening candidates", "",
             f"Ranked {len(rows)} tracks by summed ranks. Confirm by ear.", "",
             "| WAV | Duration | Attacks/s | RMS change (dB/s) | Pulse correlation |",
             "| --- | --- | --- | --- | --- |"]
    for i in np.argsort(scores, kind="stable")[:5]:
        path, (duration, density, variation, confidence) = rows[i]
        minutes, seconds = divmod(round(duration), 60)
        lines.append(f"| `{path.resolve()}` | {minutes}:{seconds:02} | "
                     f"{density:.3f} | {variation:.3f} | {confidence:.3f} |")
    (folder / "shortlist.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    shortlist(Path(sys.argv[1]))
