"""Render every fitted version from its parameter file, score it, and write index + blind manifest.

    scratch/marinas-lab/venv/bin/python tools/m23_1/synth/render.py [--out DIR]

Audio comes only from tools/m23_1/synth/params/*.json through models.py (no reference samples).
The reference audio is read here only to score and loudness-match. Output (git-ignored) goes to
scratch/m23-1-out/synth/: audio/, manifest.json (opaque ids, for tools/m23_1/blind/), key.json
(id -> model/version, keep from the listener), metrics.json and INDEX.md.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "blind"))
import loudness  # noqa: E402
import metrics  # noqa: E402
import models  # noqa: E402
import refmod  # noqa: E402

TAIL_S = 0.5  # silence after the hit so the page can loop it


def write(path, y):
    wavfile.write(path, models.SR, (np.clip(y, -1, 1) * 32767).astype(np.int16))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=refmod.OUT_ROOT + "/synth")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "audio").mkdir(parents=True, exist_ok=True)
    r, ref_st = refmod.load_ref()
    ref = refmod.mono(ref_st)
    pad = np.zeros((int(TAIL_S * models.SR), 2))
    ref_pad = np.vstack([ref_st, pad])
    ref_lufs = loudness.lufs(ref_pad, models.SR)
    write(out / "audio" / "reference_extracted.wav", ref_pad)
    cands, key, allm = [], {}, {}
    files = sorted((HERE / "params").glob("*.json"))
    # deterministic opaque order: interleave so neighbours are not the same model
    rows = []
    for f in files:
        d = json.loads(f.read_text())
        low, high = models.MODELS[d["model"]].render(d["params"], d["seed"])
        st = models.to_stereo(low, high)
        st = np.vstack([st, pad])
        g = 10 ** ((ref_lufs - loudness.lufs(st, models.SR)) / 20)
        st = st * g
        peak = np.abs(st).max()
        if peak > 0.98:
            st *= 0.98 / peak
        rows.append((d, st, g))
    order = np.random.default_rng(23).permutation(len(rows))
    for n, i in enumerate(order, 1):
        d, st, g = rows[i]
        cid = f"d-{n:02d}"
        fn = f"{cid}.wav"
        write(out / "audio" / fn, st)
        write(out / "audio" / f"{d['model']}-{d['version']}_synthesized.wav", st)
        cands.append({"id": cid, "file": f"audio/{fn}"})
        key[cid] = {"model": d["model"], "version": d["version"], "label": "synthesized"}
        allm[f"{d['model']}-{d['version']}"] = {**metrics.report(refmod.mono(st[:len(ref)]), ref),
                                                 "fit_loss": d["loss"], "gain_applied": g, "id": cid}
    (out / "manifest.json").write_text(json.dumps(
        {"reference": {"file": "audio/reference_extracted.wav"}, "candidates": cands,
         "loop": {"start": 0.0, "end": 0.45}}, indent=2))
    (out / "key.json").write_text(json.dumps(key, indent=2))
    (out / "metrics.json").write_text(json.dumps(allm, indent=1))
    lines = ["# D synth renders (hold for the user's ears)", "",
             "`reference_extracted.wav` is the extracted first hit (analysis). `*_synthesized.wav` are parametric renders, loudness matched to it.",
             "Blind page uses `manifest.json` (opaque ids). Mapping: `key.json`. Do not show it to the listener.", "",
             "| file | model | version | fit loss | stft dB (128/256/512) | centroid oct | sub Hz (ref) | xcorr |", "|---|---|---|---|---|---|---|---|"]
    for k, m in sorted(allm.items()):
        s = m["stft_db"]
        lines.append(f"| {k}_synthesized.wav ({m['id']}) | {k.split('-')[0]} | {k.split('-')[1]} | {m['fit_loss']:.1f} | "
                     f"{s[128]:.1f}/{s[256]:.1f}/{s[512]:.1f} | {m['centroid_oct']:.2f} | {m['sub_hz']:.0f} ({m['sub_hz_ref']:.0f}) | {m['waveform_xcorr']:.2f} |")
    (out / "INDEX.md").write_text("\n".join(lines) + "\n")
    print("wrote", len(cands), "candidates to", out)


if __name__ == "__main__":
    main()
