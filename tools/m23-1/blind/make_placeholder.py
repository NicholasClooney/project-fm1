"""Write placeholder blind-listening audio and manifest from a wav (default: the G baseline).

    scratch/marinas-lab/venv/bin/python tools/m23-1/blind/make_placeholder.py [--src WAV] [--out DIR]

Four candidates are variations of one segment (brighter, duller, detuned, quieter), so the page can be
exercised end to end. Loudness gains are computed by loudness.py and written to the manifest. The
output goes under scratch/m23-1-out/ (git-ignored); never commit audio.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter, resample

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loudness  # noqa: E402


def variants(x, rate):
    """Name -> processed copy of x (n, channels)."""
    def filt(kind, hz):
        b, a = butter(2, hz / (rate / 2), kind)
        return lfilter(b, a, x, axis=0)
    detuned = resample(x, int(len(x) / 1.03), axis=0)
    detuned = np.vstack([detuned, np.zeros((len(x) - len(detuned), x.shape[1]))])
    return {"bright": x + 0.6 * filt("high", 2500), "dull": filt("low", 1500),
            "detuned": detuned, "quiet": x * 0.25}


def write(path, x, rate):
    peak = max(1.0, float(np.abs(x).max()))
    wavfile.write(path, rate, (x / peak * 32000).astype(np.int16))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="scratch/marinas-lab/baseline-G/marinas-G.wav")
    ap.add_argument("--out", default="scratch/m23-1-out/blind-placeholder")
    ap.add_argument("--seconds", type=float, default=8.0)
    args = ap.parse_args()
    x, rate = loudness.read_wav(args.src)
    x = x[: int(args.seconds * rate)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write(out / "reference.wav", x, rate)
    cands = []
    for name, y in variants(x, rate).items():
        write(out / f"{name}.wav", y, rate)
        cands.append({"id": f"placeholder-{name}", "file": f"{name}.wav"})
    manifest = {"reference": {"file": "reference.wav"}, "candidates": cands,
                "loop": {"start": 0.0, "end": min(2.0, args.seconds)}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"wrote {out}/manifest.json")


if __name__ == "__main__":
    main()
