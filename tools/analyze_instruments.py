"""Per-stem instrument tags and timbre features for one decoded track.

Run in the essentia venv (see docs/research/stoneage-instruments.md), from the
main checkout root so scratch/ is shared:
    ../fm1-venvs/ess313/bin/python -I tools/analyze_instruments.py TRACK

Reads scratch/stoneage/TRACK.wav and scratch/stems/TRACK/*.wav, writes
scratch/instruments/TRACK.json. Only aggregates are written, no audio or notes.
"""
import argparse
import json
from pathlib import Path

import essentia.standard as es
import librosa as lr
import numpy as np

MODELS = Path("scratch/models")
SR = 22050
HOP = 256


def envelope_stats(y):
    """Median ADSR-style numbers over note-like events."""
    rms = lr.feature.rms(y=y, hop_length=HOP)[0]
    onsets = lr.onset.onset_detect(y=y, sr=SR, hop_length=HOP, backtrack=True, units="frames")
    out = {"attack_s": [], "decay_s": [], "sustain": [], "release_s": [], "length_s": []}
    gate = rms.max() * 0.05
    for a, b in zip(onsets, list(onsets[1:]) + [len(rms)]):
        seg = rms[a:min(b, a + int(3 * SR / HOP))]
        if len(seg) < 6 or seg.max() < gate:
            continue
        pk = int(seg.argmax())
        peak = seg[pk]
        after = seg[pk:]
        below = np.nonzero(after < 0.5 * peak)[0]
        low = np.nonzero(after < 0.1 * peak)[0]
        tail = seg[int(len(seg) * 0.4):int(len(seg) * 0.8) + 1]
        out["attack_s"].append(pk * HOP / SR)
        out["decay_s"].append((below[0] if len(below) else len(after)) * HOP / SR)
        out["sustain"].append(float(np.median(tail) / peak) if len(tail) else 0.0)
        out["release_s"].append((low[0] if len(low) else len(after)) * HOP / SR)
        out["length_s"].append(len(seg) * HOP / SR)
    res = {k: round(float(np.median(v)), 3) for k, v in out.items() if v}
    res["events"] = len(out["attack_s"])
    return res


def harmonic_stats(y):
    """Partial ratios, inharmonicity, brightness, noisiness, register, vibrato."""
    f0, voiced, prob = lr.pyin(y, fmin=65, fmax=1600, sr=SR, frame_length=2048, hop_length=512)
    good = voiced & (prob > 0.6)
    res = {"voiced_fraction": round(float(good.mean()), 3)}
    if good.sum() < 20:
        return res
    f = f0[good]
    res["register_hz"] = [round(float(x), 1) for x in np.percentile(f, [10, 50, 90])]
    res["register_midi_median"] = round(float(lr.hz_to_midi(np.median(f))), 1)
    spec = np.abs(lr.stft(y, n_fft=8192, hop_length=512)) + 1e-9
    freqs = lr.fft_frequencies(sr=SR, n_fft=8192)
    idx = np.nonzero(good)[0]
    idx = idx[::max(1, len(idx) // 120)]
    amps, devs, flat, cent = [], [], [], []
    for i in idx:
        if i >= spec.shape[1]:
            continue
        s, base = spec[:, i], f0[i]
        fund = s[np.abs(freqs - base) < 0.04 * base].max()
        row, drow = [], []
        for k in range(1, 9):
            tgt = k * base
            if tgt > SR / 2 * 0.9:
                break
            win = np.nonzero(np.abs(freqs - tgt) < 0.04 * tgt)[0]
            j = win[s[win].argmax()]
            row.append(20 * np.log10(s[j] / fund))
            drow.append(freqs[j] / tgt)
        if len(row) == 8:
            amps.append(row)
            devs.append(drow)
        flat.append(float(lr.feature.spectral_flatness(S=s[:, None])[0, 0]))
        cent.append(float((freqs * s).sum() / s.sum() / base))
    if amps:
        a = np.median(np.array(amps), axis=0)
        d = np.array(devs)
        res["harmonic_db_rel_f0"] = [round(float(x), 1) for x in a]
        res["odd_even_ratio"] = round(float(np.mean(10 ** (a[[2, 4, 6]] / 20)) / np.mean(10 ** (a[[1, 3, 5, 7]] / 20))), 2)
        res["inharmonicity"] = round(float(np.median(np.abs(d[:, 1:] - 1))), 4)
    res["noisiness_flatness"] = round(float(np.median(flat)), 4) if flat else None
    res["brightness_centroid_over_f0"] = round(float(np.median(cent)), 2) if cent else None
    res["centroid_hz"] = round(float(lr.feature.spectral_centroid(y=y, sr=SR).mean()))
    # Vibrato: 3 to 9 Hz pitch wobble over voiced runs of at least 0.6 s.
    fps = SR / 512
    depths, rates, run = [], [], []
    for v, x in list(zip(good, f0)) + [(False, 0)]:
        if v:
            run.append(x)
            continue
        if len(run) >= int(0.6 * fps):
            c = 1200 * np.log2(np.array(run) / np.median(run))
            c = c - np.convolve(c, np.ones(7) / 7, mode="same")
            sp = np.abs(np.fft.rfft(c * np.hanning(len(c))))
            fr = np.fft.rfftfreq(len(c), 1 / fps)
            band = (fr >= 3) & (fr <= 9)
            if band.any() and sp[band].max() > 3 * np.median(sp[1:]):
                rates.append(float(fr[band][sp[band].argmax()]))
                depths.append(float(np.std(c) * np.sqrt(2)))
        run = []
    res["vibrato_runs"] = len(rates)
    if rates:
        res["vibrato_rate_hz"] = round(float(np.median(rates)), 1)
        res["vibrato_depth_cents"] = round(float(np.median(depths)), 1)
    return res


def top(classes, acts, n):
    """Top n classes by mean activation, with the share of ~3 s patches where each is above 0.3."""
    acts = np.asarray(acts)
    mean, share = acts.mean(axis=0), (acts > 0.3).mean(axis=0)
    order = np.argsort(-mean)[:n]
    return {classes[i]: [round(float(mean[i]), 3), round(float(share[i]), 2)] for i in order}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track")
    ap.add_argument("--stems", default="scratch/stems")
    ap.add_argument("--out", default="scratch/instruments")
    args = ap.parse_args()
    classes = {n: json.loads((MODELS / f"{n}-discogs-effnet-1.json").read_text())["classes"]
               for n in ("mtg_jamendo_instrument", "mtg_jamendo_moodtheme")}
    embed = es.TensorflowPredictEffnetDiscogs(
        graphFilename=str(MODELS / "discogs-effnet-bs64-1.pb"), output="PartitionedCall:1")

    def head(name, output):
        return es.TensorflowPredict2D(graphFilename=str(MODELS / f"{name}-discogs-effnet-1.pb"),
                                      input="model/Placeholder", output=output)
    inst = head("mtg_jamendo_instrument", "model/Sigmoid")
    mood = head("mtg_jamendo_moodtheme", "model/Sigmoid")
    voice = head("voice_instrumental", "model/Softmax")
    sources = {"mix": Path("scratch/stoneage") / f"{args.track}.wav"}
    for p in sorted((Path(args.stems) / args.track).glob("*.wav")):
        sources[p.stem] = p
    result = {"track": args.track, "sources": {}}
    for name, path in sources.items():
        y, _ = lr.load(path, sr=SR, mono=True)
        if np.sqrt(np.mean(y ** 2)) < 1e-4:
            result["sources"][name] = {"silent": True}
            continue
        emb = embed(lr.resample(y, orig_sr=SR, target_sr=16000).astype(np.float32))
        entry = {
            "rms": round(float(np.sqrt(np.mean(y ** 2))), 4),
            "instrument_tags": top(classes["mtg_jamendo_instrument"], inst(emb), 8),
            "voice_vs_instrumental": [round(float(x), 3) for x in np.asarray(voice(emb)).mean(axis=0)],
            "envelope": envelope_stats(y),
            "timbre": harmonic_stats(y),
        }
        if name == "mix":
            entry["mood_tags"] = top(classes["mtg_jamendo_moodtheme"], mood(emb), 6)
        result["sources"][name] = entry
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / f"{args.track}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print("wrote", args.track)


if __name__ == "__main__":
    main()
