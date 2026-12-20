"""Do the distance metrics, MERT layer 8 included, find the held-out t0 notes with the averaged timbre targets?

    HF_HUB_OFFLINE=1 scratch/tools/embed-venv/bin/python -m embed.target_check [--targets scratch/targets/v1]

For every target with a held-out onset of its pitch in the t0 validation window: distance from the target to each such note
(positive) and to random positions of the window (negative, at least 0.2 s from any onset of that pitch). Reports the AUC
(share of positive-negative pairs where the positive is closer; 0.5 is chance) per metric, pooled over pitches.
"""
import argparse
import json
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from embed import metrics
from embed.extract import mert_embedder
from targets import build

SR = build.SR


def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    return float(((pos[:, None] < neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default="scratch/targets/v1")
    ap.add_argument("--grades", default="good,weak")
    a = ap.parse_args(argv)
    index = json.loads((Path(a.targets) / "index.json").read_text())["notes"]
    lo, hi = build.HELD_OUT["sabgm_t0"]
    audio = build.load_track("sabgm_t0")
    idx = json.loads((build.STEMS / "index.json").read_text())["sabgm_t0"]
    notes = [n for lane in build.midi_io.read_notes(build.STEMS / idx / "midi" / "other.mid").values() for n in lane]
    embed = mert_embedder()
    tmp = Path(tempfile.mkdtemp(dir="scratch/targets"))

    def mert_vec(x):
        p = tmp / "x.wav"
        wavfile.write(str(p), SR, x.astype(np.float32))
        return embed(p)[8].astype(np.float32).mean(0)

    cut = lambda s: np.array(audio[s - build.LEAD: s - build.LEAD + build.CORE]).mean(axis=1)
    rng = np.random.default_rng(0)
    pooled = {k: ([], []) for k in ("mert_mean_L8", "stft_sc", "mel_l1", "mfcc_l2", "chroma_cos")}
    per_pitch = {}
    for p, info in sorted(index.items(), key=lambda kv: int(kv[0])):
        if info.get("grade") not in a.grades.split(","):
            continue
        ons = [round(n["start_s"] * SR) for n in notes if n["midi"] == int(p)]
        ons = [s for s in ons if lo + build.PRE <= s <= hi - build.CORE - build.PRE]
        if len(ons) < 2:
            continue
        tmpl = np.array(wavfile.read(str(Path(a.targets) / f"note{p}.wav"))[1]).mean(axis=1)
        negs = [int(s) for s in rng.integers(lo + build.PRE, hi - build.CORE - build.PRE, 60) if all(abs(s - o) > SR // 5 for o in ons)][:3 * len(ons)]
        tv = mert_vec(tmpl)
        dist = lambda x: {"mert_mean_L8": metrics.cosine_distance(tv, mert_vec(x)), **{k: fn(x, tmpl) for k, fn in metrics.SIGNAL_METRICS.items() if k in pooled}}
        pos = [dist(cut(s)) for s in ons]
        neg = [dist(cut(s)) for s in negs]
        per_pitch[p] = {k: round(auc([d[k] for d in pos], [d[k] for d in neg]), 2) for k in pooled} | {"n_pos": len(pos)}
        for k in pooled:
            pooled[k][0].append(np.mean([d[k] for d in pos]) / np.mean([d[k] for d in neg]))
        print(p, per_pitch[p], flush=True)
    w = [v["n_pos"] for v in per_pitch.values()]
    print("AUC weighted by positives:", {k: round(float(np.average([v[k] for v in per_pitch.values()], weights=w)), 2) for k in pooled})
    (Path(a.targets) / "target_check.json").write_text(json.dumps(per_pitch, indent=1))


if __name__ == "__main__":
    main()
