"""Separate a wav into stems with demucs, then transcribe each stem to MIDI with basic-pitch.

Usage (from experiments/stone-age-fm-mk2/): python3 tools/run_stems.py INPUT.wav [--force]

Stdlib only. It drives the two isolated venvs in scratch/tools/ through their CLIs, fully
offline. Output is cached by the sha256 of the input in scratch/stems/<sha16>/:
  stems/<name>.wav   demucs htdemucs stems (drums, bass, other, vocals)
  midi/<name>.mid    basic-pitch transcription of each stem
  meta.json          input path, sha256, tool versions
A second run on the same bytes prints the cached folder and does nothing.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TOOLS = HERE / "scratch" / "tools"
OUT_ROOT = HERE / "scratch" / "stems"


def tool_env():
    env = dict(os.environ)
    env.update(
        UV_CACHE_DIR=str(TOOLS / "uv-cache"),
        TORCH_HOME=str(TOOLS / "torch"),
        HF_HOME=str(TOOLS / "hf"),
        XDG_CACHE_HOME=str(TOOLS / "xdg"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        PYTHONNOUSERSITE="1",
    )
    return env


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, env):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, env=env)


def process(wav, force=False):
    wav = Path(wav).resolve()
    sha = sha256_file(wav)
    out = OUT_ROOT / sha[:16]
    if (out / "meta.json").exists() and not force:
        print(f"cached: {out}")
        return out
    if out.exists():
        shutil.rmtree(out)
    env = tool_env()
    work = out.with_name(out.name + ".partial")
    if work.exists():
        shutil.rmtree(work)
    (work / "stems").mkdir(parents=True)
    (work / "midi").mkdir()

    raw = work / "demucs"
    run([TOOLS / "demucs-venv/bin/demucs", "-n", "htdemucs", "-d", "cpu", "-o", raw, wav], env)
    for stem in sorted((raw / "htdemucs" / wav.stem).glob("*.wav")):
        shutil.move(stem, work / "stems" / stem.name)
    shutil.rmtree(raw)

    for stem in sorted((work / "stems").glob("*.wav")):
        run([TOOLS / "bp-venv/bin/basic-pitch", work / "midi", stem], env)
    for mid in (work / "midi").glob("*_basic_pitch.mid"):
        mid.rename(mid.with_name(mid.name.replace("_basic_pitch", "")))

    meta = {"input": str(wav), "sha256": sha, "demucs": "4.1.0 htdemucs", "basic_pitch": "0.4.0"}
    (work / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    work.rename(out)
    print(f"done: {out}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("wav")
    ap.add_argument("--force", action="store_true", help="ignore the cache")
    args = ap.parse_args()
    process(args.wav, args.force)


if __name__ == "__main__":
    sys.exit(main())
