"""Set one mixer level per drum voice so the synthesized layer carries the target's energy.

    python -I tools/t1_drums_trim.py <target.wav> <t1_drums.mid> <kit.json> [--limit-db 9] [--rounds 3]

t1_drums_transcribe.py fits note loudness on spectral magnitudes, which leaves
the layer too quiet wherever a voice's shape differs from the hit it stands
for. This step keeps the notes and their velocities and changes only
`gain_db` of each voice in the kit: energy per mel band and whole bar of the
target is explained as a sum of the voices' energies (non-negative least
squares, every band weighted by its own mean), and each voice moves by at
most --limit-db. Whole bars, because a cell shorter than a hit favours a
voice whose decay matches and shrinks the others again. Tone is not touched. See docs/research/t1-synth-drums.md.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.optimize import nnls

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_drums_lib as lib
import t1_drums_render as rend

NFFT, HOP = 2048, 512
STEP_FRAMES = lib.BAR // HOP  # frames summed into one time cell: a whole bar
NMEL = 24


def cells(x, frames):
    """Energy per mel band and time cell of a mono signal."""
    p = lib.melpow(x, NFFT, HOP, NMEL)[:, :frames]
    n = p.shape[1] // STEP_FRAMES
    return p[:, :n * STEP_FRAMES].reshape(p.shape[0], n, STEP_FRAMES).mean(2)


def trims(target, layers, limit_db):
    """dB change per voice: non-negative least squares on band energies, clipped to the limit."""
    weight = 1.0 / np.maximum(target.mean(1, keepdims=True), target.mean() * 1e-4)
    a = np.array([(layer * weight).ravel() for layer in layers]).T
    sol, _ = nnls(a, (target * weight).ravel())
    return np.clip(10 * np.log10(np.maximum(sol, 1e-6)), -limit_db, limit_db)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("mid")
    ap.add_argument("kit")
    ap.add_argument("--limit-db", type=float, default=9.0)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--fm1-core")
    a = ap.parse_args()
    length = lib.BARS * lib.BAR
    y, _ = sf.read(a.target)
    mono = y.mean(1)[:length]
    frames = length // HOP
    target = cells(mono, frames)
    kit_path = Path(a.kit)
    raw = json.loads(kit_path.read_text())
    emu = lib.load_emu(a.fm1_core)
    total = {v["name"]: 0.0 for v in raw["voices"]}
    for _ in range(a.rounds):
        kit = rend.load_kit(kit_path)
        player = rend.Player(emu, kit)
        notes = rend.read_notes(a.mid)
        names = [v["name"] for v in kit["voices"] if any(n["voice"] == v["name"] for n in notes)]
        layers = [cells(player.layer(notes, length, only=[name]).mean(1), frames) for name in names]
        change = trims(target, layers, a.limit_db / a.rounds)
        for v in raw["voices"]:
            if v["name"] in names:
                d = float(change[names.index(v["name"])])
                v["gain_db"] = round(v.get("gain_db", 0.0) + d, 2)
                total[v["name"]] += d
        kit_path.write_text(json.dumps(raw, indent=1) + "\n")
    print("; ".join(f"{k} {v:+.1f}" for k, v in total.items()))


if __name__ == "__main__":
    main()
