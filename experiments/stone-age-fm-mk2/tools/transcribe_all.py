"""Run demucs + basic-pitch over the 11 source oggs, cached and resumable.

Usage (from experiments/stone-age-fm-mk2/): python3 tools/transcribe_all.py [--ogg-dir DIR] [NAME ...]
Background: nohup python3 tools/transcribe_all.py > scratch/transcribe.log 2>&1 &

Each ogg is decoded once to scratch/wav/<name>.wav (44.1 kHz stereo, what demucs expects),
then tools/run_stems.py caches stems and MIDI under scratch/stems/<sha16>/. A finished input
is skipped; a killed run resumes at the first unfinished file. scratch/stems/index.json maps
each name to its cache folder. Stdlib only, offline.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_stems  # noqa: E402

HERE = run_stems.HERE
DEFAULT_OGGS = HERE / "scratch" / "samgir-agent" / "upload"
WAV_DIR = HERE / "scratch" / "wav"
INDEX = run_stems.OUT_ROOT / "index.json"


def decode(ogg, wav, runner=subprocess.run):
    if wav.exists():
        return wav
    wav.parent.mkdir(parents=True, exist_ok=True)
    tmp = wav.with_suffix(".part.wav")
    runner(["ffmpeg", "-v", "error", "-y", "-i", str(ogg), "-ac", "2", "-ar", "44100", str(tmp)], check=True)
    tmp.rename(wav)
    return wav


def run_all(oggs, process=run_stems.process, decoder=decode, clock=time.monotonic):
    index = json.loads(INDEX.read_text()) if INDEX.exists() else {}
    for ogg in oggs:
        t = clock()
        out = process(decoder(ogg, WAV_DIR / (ogg.stem + ".wav")))
        index[ogg.stem] = out.name
        INDEX.parent.mkdir(parents=True, exist_ok=True)
        INDEX.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
        print(f"[{ogg.stem}] {out.name} {clock() - t:.0f}s", flush=True)
    return index


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*", help="stems of the oggs to run (default all)")
    ap.add_argument("--ogg-dir", type=Path, default=DEFAULT_OGGS)
    a = ap.parse_args()
    oggs = sorted(a.ogg_dir.glob("*.ogg"))
    if a.names:
        oggs = [o for o in oggs if o.stem in a.names or o.stem.removeprefix("sabgm_") in a.names]
    run_all(oggs)


if __name__ == "__main__":
    main()
