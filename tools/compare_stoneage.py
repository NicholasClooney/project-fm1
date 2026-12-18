"""Compare signed lead intervals and complete eighth-slot bars across 64 seeds."""
from collections import Counter
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import stoneage


def distance(actual, target):
    """Total variation distance, 0 identical and 1 disjoint."""
    return sum(abs(actual[k] / sum(actual.values()) - target.get(k, 0) / sum(target.values()))
               for k in actual.keys() | target.keys()) / 2


def compare(name, profile):
    stats = profile["track"]["notes"]
    intervals, rhythms = Counter(), Counter()
    for seed in range(64):
        bars = [["."] * 8 for _ in range(stats["bar_count"])]
        previous = None
        for step, pitch, _, gate, _ in stoneage.phrase(name, profile, random.Random(seed)):
            bars[step // 8][step % 8] = "x"
            if pitch >= 55:
                if previous is not None and step - stop < 2:
                    intervals[str(pitch - previous)] += 1
                previous, stop = pitch, step + gate
        rhythms.update("".join(bar) for bar in bars)
    return (distance(intervals, stats["lead_interval_counts_semitones"]),
            distance(rhythms, stats["common_bar_counts"]))


if __name__ == "__main__":
    profiles = json.loads((ROOT / "profiles/stoneage.json").read_text())
    for name in ("town", "battle"):
        interval, rhythm = compare(name, profiles[name])
        print(f"{name} TV distance: interval {interval:.3f}, rhythm {rhythm:.3f}")
