"""Embed the pairwise pool clips (scratch/pairwise/*.wav) with CLAP and MERT and write scratch/calibrate/embed.json:
per clip, the MERT frame-cosine distance to original.wav at every layer and the CLAP cosine distance.
Run in the embed venv, offline: HF_HUB_OFFLINE=1 scratch/tools/embed-venv/bin/python -m embed.pairwise_vectors
"""
import json
from pathlib import Path

import numpy as np

from embed import metrics
from embed.extract import clap_embedder, mert_embedder

POOL = Path("scratch/pairwise")
OUT = Path("scratch/calibrate/embed.json")


def main():
    wavs = sorted(POOL.glob("*.wav"))
    mert, clap = mert_embedder(), clap_embedder()
    v = {w.stem: (mert(w).astype(np.float32), clap(w)) for w in wavs}
    om, oc = v["original"]
    out = {}
    for k, (m, c) in v.items():
        out[k] = {"clap": metrics.cosine_distance(c, oc),
                  **{f"mert_L{l}": metrics.frame_cosine_distance(m[l], om[l]) for l in range(13)}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    print(f"{len(out)} clips -> {OUT}")


if __name__ == "__main__":
    main()
