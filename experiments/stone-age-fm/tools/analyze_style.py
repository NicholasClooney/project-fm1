"""Print aggregate mix statistics for one decoded reference per style label."""
import argparse
from collections import Counter
import json

import librosa as lr
import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import find_peaks

SR = 22050
HOP = 512
NAMES = "C Db D Eb E F Gb G Ab A Bb B".split()
# Krumhansl-Kessler profiles, starting at the tonic.
KEYS = {
    "major": [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
    "minor": [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
}


def harmony(chroma, bpm):
    scores = [(np.corrcoef(chroma.mean(axis=1), np.roll(profile, i))[0, 1], name + " " + mode)
              for mode, profile in KEYS.items() for i, name in enumerate(NAMES)]
    # Smooth over two beats to suppress passing tones.
    width = round(SR / HOP * 120 / (bpm or 120))
    windows = lr.util.sync(chroma, np.arange(0, chroma.shape[1], width))
    templates = [(root, quality, np.roll(np.eye(12)[notes].sum(axis=0), root))
                 for root in range(12)
                 for quality, notes in {"major": [0, 4, 7], "minor": [0, 3, 7],
                                        "dim": [0, 3, 6], "sus4": [0, 5, 7]}.items()]
    best = np.argmax(np.stack([t[2] for t in templates]) @ windows, axis=0)
    qualities = Counter(templates[i][1] for i in best)
    moves = Counter(int((b // 4 - a // 4) % 12) for a, b in zip(best, best[1:])
                    if b // 4 != a // 4)
    return {
        "key_candidates_r": {key: round(float(r), 3) for r, key in sorted(scores, reverse=True)[:2]},
        "chord_changes_per_min": round(np.count_nonzero(np.diff(best)) * SR * 60 / (HOP * chroma.shape[1]), 2),
        "quality_fraction": {k: round(v / len(best), 3) for k, v in qualities.most_common()},
        "common_root_moves_semitones_mod12": [m for m, _ in moves.most_common(3)],
    }


def sections(chroma, duration):
    # Compare the four seconds on either side of each one-second boundary.
    blocks = lr.util.sync(chroma, np.arange(0, chroma.shape[1], round(SR / HOP)))
    if blocks.shape[1] < 8:
        return [round(duration, 2)] * 3
    novelty = [np.linalg.norm(blocks[:, i-4:i].mean(1) - blocks[:, i:i+4].mean(1))
               for i in range(4, blocks.shape[1] - 3)]
    peaks, _ = find_peaks(novelty, distance=8, prominence=np.std(novelty))
    boundaries = (peaks + 4) * round(SR / HOP) * HOP / SR
    lengths = np.diff(np.r_[0, boundaries, duration])
    return np.round(np.percentile(lengths, [0, 50, 100]), 2).tolist()


def analyze(path, *, allow_short=False):
    y, _ = lr.load(path, sr=SR)
    duration = len(y) / SR
    if (duration < 10 and not allow_short) or not np.any(y):
        raise ValueError("Expected at least ten seconds of non-silent music")
    onset = lr.onset.onset_strength(y=y, sr=SR)
    bpm = float(np.asarray(lr.beat.beat_track(onset_envelope=onset, sr=SR)[0]).item())
    attacks = lr.onset.onset_detect(onset_envelope=onset, sr=SR)
    rms = lr.feature.rms(y=y)[0]
    centroid = lr.feature.spectral_centroid(y=y, sr=SR)[0]
    active = rms > rms.max() * 0.01
    # C1 through B6. Suppress short transients before folding into pitch classes.
    bins = median_filter(abs(lr.cqt(y, sr=SR, n_bins=72, tuning=None)), size=(1, 9))
    # CQT resampling can produce one extra frame at the tail.
    frames = min(bins.shape[1], len(active))
    pitches = 24 + bins[:, :frames][:, active[:frames]].argmax(axis=0)
    chroma = lr.util.normalize(bins[24:].reshape(4, 12, -1).sum(axis=0), norm=1)
    return {
        "duration_s": round(duration, 2),
        "bpm": round(bpm, 2),
        "onsets_per_s": round(len(attacks) / duration, 2),
        "median_centroid_hz": round(float(np.median(centroid[active]))),
        "rms_dbfs_p10_p50_p90": np.round(np.percentile(lr.amplitude_to_db(rms), [10, 50, 90]), 2).tolist(),
        "dominant_midi_p10_p90": np.rint(np.percentile(pitches, [10, 90])).astype(int).tolist(),
        "section_s_min_median_max": sections(chroma, duration),
        **harmony(chroma, bpm),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references", nargs="+", metavar="LABEL=FILE")
    args = parser.parse_args()
    result = {}
    for ref in args.references:
        label, _, path = ref.partition("=")
        if not label or not path or label in result:
            parser.error("Supply one LABEL=FILE per unique style")
        result[label] = analyze(path)
    print(json.dumps(result, indent=2, allow_nan=False))
