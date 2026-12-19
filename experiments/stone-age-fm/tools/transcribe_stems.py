"""Transcribe separated StoneAge stems into note and drum-hit lists (scratch use only).

Usage: python tools/transcribe_stems.py STEMS_DIR OUT_DIR TRACK [TRACK...]
Pitched stems go through Basic Pitch (ONNX, CPU). Drums are split into kick,
snare and hat onsets by spectral band. Output stays in gitignored scratch/.
"""
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np


def drum_hits(path):
    import soundfile as sf
    from scipy.signal import butter, sosfilt, find_peaks
    audio, sr = sf.read(path)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    bands = {"kick": (30, 150), "snare": (150, 2500), "hat": (5000, min(10000, sr // 2 - 100))}
    hop = 256
    hits = []
    for name, (lo, hi) in bands.items():
        sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
        env = np.abs(sosfilt(sos, audio))
        frames = env[: len(env) // hop * hop].reshape(-1, hop).mean(axis=1)
        flux = np.maximum(np.diff(frames, prepend=0), 0)
        peaks, _ = find_peaks(flux, height=flux.max() * 0.25, distance=int(0.06 * sr / hop))
        hits += [[round(float(p * hop / sr), 4), name, round(float(flux[p] / flux.max()), 3)] for p in peaks]
    return sorted(hits)


def main(stems, out, tracks):
    from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
    from basic_pitch.inference import Model, predict
    model = Model(build_icassp_2022_model_path(FilenameSuffix.onnx))
    for track in tracks:
        dest = Path(out) / track
        dest.mkdir(parents=True, exist_ok=True)
        for stem in ("bass", "other", "vocals"):
            with redirect_stdout(sys.stderr):
                events = predict(str(Path(stems) / track / f"{stem}.wav"), model_or_model_path=model)[2]
            notes = [[round(float(s), 4), round(float(e), 4), int(p), round(float(a), 3)] for s, e, p, a, *_ in events]
            (dest / f"{stem}.json").write_text(json.dumps(sorted(notes)))
        (dest / "drums.json").write_text(json.dumps(drum_hits(Path(stems) / track / "drums.wav")))
        print("done", track, file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
