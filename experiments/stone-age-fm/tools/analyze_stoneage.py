"""Summarize manifest kinds without exporting audio or ordered note events."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

import numpy as np

# Allow isolated Python (-I) to import the sibling analyzer.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_style import NAMES, analyze


def percentiles(values):
    return np.percentile(values, [10, 50, 90]).round(2).tolist() if values else []


def chord_runs(notes, tonic):
    """Match duration-weighted major/minor triads in two-beat windows."""
    windows = defaultdict(Counter)
    for start, end, pitch in notes:
        for i in range(int(start // 2), int(np.ceil(end / 2))):
            overlap = min(end, 2*i + 2) - max(start, 2*i)
            windows[i][(pitch - tonic) % 12] += overlap
    run = []
    for i in range(max(windows, default=-1) + 1):
        weights = windows[i]
        matches = sorted((weights[root] + weights[(root + third) % 12] + weights[(root + 7) % 12],
                          f"{root}{quality}")
                         for root in weights for third, quality in [(3, "m"), (4, "M")]
                         if (root + third) % 12 in weights)
        if not matches or (len(matches) > 1 and matches[-1][0] == matches[-2][0]):
            run.clear()
            continue
        chord = matches[-1][1]
        if not run or run[-1] != chord:
            run.append(chord)
            if len(run) >= 3:
                yield " ".join(run[-3:])


def summarize_notes(rows, *, complete=False):
    intervals, patterns, chords = Counter(), Counter(), Counter()
    degrees = [0] * 12
    leads, bass, durations, phrases = [], [], [], []
    for mix, events in rows:
        tonic = NAMES.index(next(iter(mix["key_candidates_r"])).split()[0])
        rate = mix["bpm"] / 60
        notes = sorted((float(s)*rate, float(e)*rate, int(p)) for s, e, p, *_ in events)
        chords.update(chord_runs(notes, tonic))
        # Highest new upper note in each sixteenth slot approximates a lead.
        line = {}
        for start, end, pitch in notes:
            durations.append(end - start)
            if pitch < 48:
                bass.append(pitch)
            if pitch >= 55:
                slot = round(start * 4)
                line[slot] = max(line.get(slot, (0, 0, 0)), (pitch, start, end))

        bars = [["."] * 8 for _ in range(int(mix["duration_s"] * rate / 4))]
        for start, _, _ in notes:
            bar, pos = divmod(round(start * 2), 8)
            if bar < len(bars):
                bars[bar][pos] = "x"
        previous = None
        for pitch, start, end in line.values():
            leads.append(pitch)
            degrees[(pitch - tonic) % 12] += 1
            if previous is None or start - stop >= 1:
                if previous is not None:
                    phrases.append(stop - first)
                first = start
                stop = end
            else:
                intervals[pitch - previous] += 1
                stop = max(stop, end)
            previous = pitch
        if previous is not None:
            phrases.append(stop - first)
        patterns.update("".join(bar) for bar in bars)

    def repeated(counts):
        if complete:
            return dict(counts.most_common())
        return {k: n for k, n in counts.most_common(5) if n >= 2}

    return {
        "note_count": len(durations),
        "duration_beats_p10_p50_p90": percentiles(durations),
        "lead_midi_p10_p50_p90": percentiles(leads),
        "bass_midi_p10_p50_p90": percentiles(bass),
        "lead_degree_counts_from_tonic": degrees,
        "lead_interval_counts_semitones": dict(sorted(intervals.items())),
        "phrase_count": len(phrases),
        "phrase_beats_p10_p50_p90": percentiles(phrases),
        "bar_count": patterns.total(),
        "common_bar_counts": repeated(patterns),
        "chord_triple_count": chords.total(),
        "common_chord_triples": repeated(chords),
    }


def summarize(rows):
    mixes = [mix for mix, _ in rows]
    result = {"track_count": len(rows)}
    spread = {}
    for mix in mixes:
        low, _, high = mix["rms_dbfs_p10_p50_p90"]
        mix["dynamic_range_db"] = high - low
    for key, value in mixes[0].items():
        if isinstance(value, dict) or key == "common_root_moves_semitones_mod12":
            continue
        data = np.array([mix[key] for mix in mixes])
        result[key] = data.mean(axis=0).round(2).tolist()
        spread[key] = [fn(data, axis=0).round(2).tolist() for fn in (np.std, np.min, np.max)]
    result["std_min_max"] = spread
    result["quality_fraction"] = {
        q: round(sum(m["quality_fraction"].get(q, 0) for m in mixes) / len(rows), 3)
        for q in ("major", "minor", "dim", "sus4")
    }
    keys = defaultdict(list)
    moves = Counter()
    for mix in mixes:
        for key, r in mix["key_candidates_r"].items():
            keys[key].append(r)
        moves.update(mix["common_root_moves_semitones_mod12"])
    ranked = sorted(keys, key=lambda k: (len(keys[k]), np.mean(keys[k])), reverse=True)
    result["key_candidates_r"] = {k: round(float(np.mean(keys[k])), 3) for k in ranked[:2]}
    result["common_root_moves_semitones_mod12"] = [m for m, _ in moves.most_common(3)]
    result["notes"] = summarize_notes(rows)
    return result


def track_profile(path, track, mix, events, model):
    """Separate upper-register detections from the bass-heavy mixes."""
    import soundfile as sf
    from scipy.signal import butter, sosfilt
    from tempfile import TemporaryDirectory
    from basic_pitch.inference import predict

    audio, sr = sf.read(path)
    upper = sosfilt(butter(6, 240, "highpass", fs=sr, output="sos"), audio, axis=0)
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        file = Path(tmp) / "upper.wav"
        sf.write(file, upper / abs(upper).max(), sr)
        high = predict(str(file), model_or_model_path=model)[2]
    start = track["loop_start"]
    bpm, mode = {"town": (100, "D major"), "battle": (160, "G minor")}[track["kind"]]
    grid = dict(mix, bpm=bpm, duration_s=mix["duration_s"] - start,
                key_candidates_r={mode: None})
    combined = [(s-start, e-start, p) for s, e, p, *_ in events if s >= start and p < 55]
    combined.extend((s-start, e-start, p) for s, e, p, *_ in high if s >= start and p >= 55)
    # Count the final complete bar despite sub-frame encoder trimming.
    grid["duration_s"] = round(grid["duration_s"] * bpm / 240) * 240 / bpm
    return dict(id=track["id"], loop_start=start, bpm=bpm, mode=mode,
                notes=summarize_notes([(grid, combined)], complete=True))


def profile(directory):
    from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
    from basic_pitch.inference import Model, predict

    model = Model(build_icassp_2022_model_path(FilenameSuffix.onnx))

    references = {"town": "sabgm_t1", "field": "sabgm_f0",
                  "battle": "sabgm_b0", "dungeon": "sabgm_d2"}
    result = {}
    groups = defaultdict(list)
    for track in json.loads((directory / "manifest.json").read_text())["tracks"]:
        path = directory / Path(track["file"]).name
        mix = analyze(path, allow_short=True)
        if mix["bpm"] <= 0:
            raise ValueError(f"No beat estimate for {path}")
        with redirect_stdout(sys.stderr):
            events = predict(str(path), model_or_model_path=model)[2]
        kind = track["kind"]
        if references.get(kind) == track["id"]:
            result[kind] = mix.copy()
            if kind in ("town", "battle"):
                result[kind]["track"] = track_profile(path, track, mix, events, model)
        groups[kind].append((mix, events))
    for kind, rows in groups.items():
        if kind in references and kind not in result:
            raise ValueError(f"Missing playback reference {references[kind]}")
        result.setdefault(kind, {})["aggregate"] = summarize(rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(profile(parser.parse_args().directory), indent=2, allow_nan=False))
