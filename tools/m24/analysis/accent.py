"""Per-hit accent of the 7 hits inside the clip, measured against the first hit, written to `synth/params/accent.json`.

    ../marinas-lab/venv/bin/python -m tools.m24.analysis.accent [--out FILE]

Gains are least-squares gains of each hit against the first hit per band (right channel, 60 ms after the hit
start), mapped to layers: body = mean of the 250-700 and 700-1500 Hz gains, click = mean of 1500-4000 and
4000-10000, noise = the 4000-10000 gain, sub = amplitude of the 64/87 Hz tone against the first hit's.
The 7 entries follow the clip order (clip time = track time - 0.089 s). Numbers only, no audio.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from .. import paths
from . import evidence as E


def build(ev=None):
    ev = ev or E.build()
    h = ev["hits"]
    g = ev["gains"]
    sub = ev["sub_per_hit"]
    mean = lambda a, b, i: round(0.5 * (g[a]["gain_db"][i] + g[b]["gain_db"][i]), 1)
    rows = []
    for i in range(1, len(h["track_start_s"])):
        rows.append({"clip_onset_s": round(h["clip_onset_s"][i], 4), "track_start_s": round(h["track_start_s"][i], 4),
                     "ncc_vs_first_hit": round(g["700-1500"]["ncc"][i], 2),
                     "sub_hz": round(sub[i]["f_hz"], 1),
                     "gain_db": {"body": mean("250-700", "700-1500", i), "click": mean("1500-4000", "4000-10000", i),
                                 "noise": g["4000-10000"]["gain_db"][i], "sub": round(sub[i]["db"] - sub[0]["db"], 1)}})
    return {"note": "relative to the first hit of the track (gain 0 dB, 63.5 Hz sub); measured, see docs/research/m24-layered-hit.md",
            "first_hit_sub_hz": round(sub[0]["f_hz"], 1), "hits": rows}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "synth/params/accent.json"))
    a = ap.parse_args(argv)
    d = build()
    Path(a.out).write_text(json.dumps(d, indent=1) + "\n")
    for r in d["hits"]:
        print(r["clip_onset_s"], r["gain_db"], r["sub_hz"], r["ncc_vs_first_hit"])


if __name__ == "__main__":
    main()
