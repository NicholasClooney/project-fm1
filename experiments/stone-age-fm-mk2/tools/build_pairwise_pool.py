"""Build the pairwise review pool: 3 s stereo excerpts from one fixed window of the original.

Usage (from experiments/stone-age-fm-mk2/): uv run python tools/build_pairwise_pool.py [--out scratch/pairwise]

Sources (paths are flags, defaults are the M30 worktrees): part C one-axis candidates
(axes/candidates/*.wav + original.wav), the top-rated candidates of earlier rounds (round
results.json), and part A degraded clips of seed 0 as known-damage anchors. Everything is brought to
22,050 Hz stereo (mono is copied to both channels, 44,100 Hz is decimated by two), cut at the same
window, faded 10 ms at both ends, written as 16-bit wav. Audio stays in scratch, never in Git.
"""
import argparse
import json
import wave
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

RATE = 22050
START_S, LEN_S, FADE_S = 1.0, 3.0, 0.010
ANCHORS = ["wrong_notes-shift", "muddy-eq", "harsh-eq", "thin-lowcut", "dry-tail", "level-gain", "timing-jitter", "width-side", "pan-balance"]
ROUND_DIRS = {3: "m28-1-c", 4: "m28-1-e", 5: "m29-sweep"}  # round -> worktree folder under --scratch-root; override with --round-dir N=NAME


def read(path):
    with wave.open(str(path)) as w:
        n, ch, rate, width = w.getnframes(), w.getnchannels(), w.getframerate(), w.getsampwidth()
        assert width == 2, path
        x = np.frombuffer(w.readframes(n), "<i2").reshape(-1, ch).astype(np.float64) / 32768
    if ch == 1:
        x = np.repeat(x, 2, axis=1)
    if rate == 2 * RATE:
        x = resample_poly(x, 1, 2, axis=0)
    elif rate != RATE:
        raise ValueError(f"{path}: {rate} Hz")
    return x


def excerpt(x):
    a = int(START_S * RATE)
    y = x[a:a + int(LEN_S * RATE)].copy()
    f = int(FADE_S * RATE)
    ramp = np.linspace(0, 1, f)[:, None]
    y[:f] *= ramp
    y[-f:] *= ramp[::-1]
    return y


def write(path, y):
    pcm = np.clip(np.round(y * 32767), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def top_rounds(scratch_root, per_round):
    """Best-rated candidates of each earlier round, ties broken by id."""
    for rnd, wt in ROUND_DIRS.items():
        base = Path(scratch_root) / wt / "experiments/stone-age-fm-mk2/scratch/rounds" / f"round{rnd}"
        res = json.loads((base / "results.json").read_text())["by_id"]
        ranked = sorted((k for k, v in res.items() if v.get("rating") and (base / "candidates" / f"{k}.wav").exists()),
                        key=lambda k: (-res[k]["rating"], k))
        for k in ranked[:per_round]:
            yield f"round{rnd}-{k}", base / "candidates" / f"{k}.wav", f"round {rnd} rated {res[k]['rating']}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default="scratch/pairwise")
    ap.add_argument("--scratch-root", default="../../..", help="folder holding the m30-a, m30-c ... worktrees")
    ap.add_argument("--round-dir", action="append", default=[], metavar="N=NAME", help="worktree folder holding round N (repeatable); defaults 3=m28-1-c 4=m28-1-e 5=m29-sweep")
    ap.add_argument("--cands-dir", default="m30-c", help="worktree folder with the part C one-axis candidates")
    ap.add_argument("--cands-subdir", default="axes/candidates", help="folder under the worktree scratch holding the candidates, e.g. axes/candidates2")
    ap.add_argument("--degraded-dir", default="m30-a", help="worktree folder with the part A degraded clips")
    ap.add_argument("--per-round", type=int, default=2)
    ap.add_argument("--level", type=int, default=3, help="degradation level 0-5 of the anchors")
    args = ap.parse_args(argv)
    root = Path(args.scratch_root)
    ROUND_DIRS.update({int(k): v for k, v in (r.split("=", 1) for r in args.round_dir)})
    mk2 = "experiments/stone-age-fm-mk2/scratch"
    cands = root / args.cands_dir / mk2 / args.cands_subdir
    degr = root / args.degraded_dir / mk2 / "degrade/audio"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    clips = []
    def add(cid, kind, label, src, weight=1.0):
        write(out / f"{cid}.wav", excerpt(read(src)))
        clips.append({"id": cid, "file": f"{cid}.wav", "kind": kind, "label": label, "weight": weight})

    write(out / "original.wav", excerpt(read(cands / "original.wav")))
    for name in json.loads((cands / "report.json").read_text()):
        add(f"axis-{name}", "axis", name, cands / f"{name}.wav")
    for cid, src, label in top_rounds(root, args.per_round):
        add(cid, "earlier-round", label, src)
    add("anchor-clean", "reference-check", "undamaged original (must rank first)", degr / "original-clean-s0.wav", 0.5)
    for ax in ANCHORS:
        add(f"anchor-{ax}-L{args.level}", "anchor", f"{ax} level {args.level}", degr / f"original-{ax}-L{args.level}-s0.wav", 0.6)

    manifest = {"window": {"start_s": START_S, "len_s": LEN_S, "rate": RATE, "fade_s": FADE_S},
                "original": {"file": "original.wav"}, "clips": clips}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"{len(clips)} clips in {out}")


if __name__ == "__main__":
    main()
