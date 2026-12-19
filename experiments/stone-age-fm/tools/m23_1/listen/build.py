"""Build labelled listening WAVs and the LISTEN.md index for the M23-1 opening.

Run from experiments/stone-age-fm:  ../../scratch/marinas-lab/venv/bin/python -W ignore -m tools.m23_1.listen.build
Needs the part A outputs (python -m tools.m23_1.analysis.separate / first_hit). Outputs go to
scratch/m23-1-out/listen/ (git-ignored). Every file is labelled extracted, separated or synthesized.
All files are RMS-matched (see gain in LISTEN.md) so loudness does not bias listening.
"""
import json
from scipy.signal import resample_poly
from ..analysis.common import *
from ..analysis.resample_match import band

AN = OUT
LISTEN = os.path.join(os.path.dirname(OUT), "listen")
TARGET_RMS = 0.10
REPLAYS = [0.014, 1.8546, 2.463, 4.3041, 4.9113, 6.7532, 7.3607]
FILES = []   # (file, label, description, gain)


def rd(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float64)
    return x / 32768.0 if x.dtype != np.float32 else x


def emit(name, x, label, desc):
    x = np.asarray(x, dtype=np.float64)
    r = float(np.sqrt((x ** 2).mean())) + 1e-12
    g = TARGET_RMS / r
    y = x * g
    pk = np.abs(y).max()
    if pk > 0.98:
        y *= 0.98 / pk; g *= 0.98 / pk
    save(os.path.join(LISTEN, name), y)
    FILES.append((name, label, desc, g))


def fade(x, ms=8):
    n = int(ms / 1000 * SR); w = np.ones(len(x))
    w[:n] = np.linspace(0, 1, n); w[-n:] = np.linspace(1, 0, n)
    return x * (w[:, None] if x.ndim == 2 else w)


def main():
    x = load("sabgm_t0.wav", 9.0); mid = x.mean(1)
    st = lambda n: rd(os.path.join(AN, "stems", "sabgm_t0_" + n + ".wav"))
    fh = lambda n: rd(os.path.join(AN, "first_hit", n))
    # 1 original
    emit("01_original_opening_extracted.wav", x, "extracted", "first 9 s of sabgm_t0, stereo, 22.05 kHz 8-bit source")
    # 2 percussion, 3 bass
    perc = st("hpss_percussive"); hi150 = st("band_above150"); lo150 = st("band_below150")
    emit("02a_percussion_hpss_separated.wav", perc, "separated", "HPSS percussive stem (mid). Leaks the bass attack")
    emit("02b_percussion_above150_separated.wav", band(perc, 150, None), "separated", "HPSS percussive stem, high-passed 150 Hz: bass attack mostly gone")
    emit("03a_bass_below150_separated.wav", lo150, "separated", "mid below 150 Hz (bass band)")
    emit("03b_bass_nmf_c1_c3_separated.wav", st("nmf8_c1") + st("nmf8_c3"), "separated", "NMF components 1 and 3 (peaks 65 and 86 Hz)")
    # 4 candidate voices
    for k, d in ((5, "NMF c5: 350-520 Hz percussive layer, many onsets"), (6, "NMF c6: 366 Hz peak, sparse onsets"), (4, "NMF c4: 5 kHz-centroid layer, starts after 5 s")):
        emit("04_candidate_nmf_c%d_separated.wav" % k, st("nmf8_c%d" % k), "separated", "candidate voice, " + d)
    sr, g = wavfile.read(os.path.join(SCRATCH, "marinas-lab", "baseline-G", "marinas-G.wav"))
    g = g.astype(np.float64); g = resample_poly(g, SR, sr)[: int(9 * SR)]
    emit("04_candidate_G_render_synthesized.wav", g, "synthesized", "frozen baseline G render, first 9 s, not time-aligned to the source")
    # 5 single hit
    emit("05a_single_hit_raw_extracted.wav", fh("hit1_raw_stereo_extracted.wav"), "extracted", "first hit, 0-0.13 s, stereo: percussive hit + bass tone")
    emit("05b_single_hit_percussive_avg_extracted.wav", fh("hit1_click_above300_avg_of_replays_extracted.wav"), "extracted", "above 300 Hz, mean of 7 aligned replays (percussive layer, bass averaged out)")
    emit("05c_single_hit_bass_below300_separated.wav", fh("hit1_sub_below300_separated.wav"), "separated", "below 300 Hz part of the first hit (62 Hz tone)")
    for nm, f in (("05a", "05a_single_hit_raw_extracted.wav"), ("05b", "05b_single_hit_percussive_avg_extracted.wav")):
        h = rd(os.path.join(LISTEN, f)); gap = np.zeros((int(0.5 * SR),) + h.shape[1:])
        emit(nm + "_x4_gap500ms_" + f.split("_", 1)[1], np.concatenate([h, gap] * 4), "extracted", "the same hit 4 times, 0.5 s apart (loop listening)")
    # 6 repeated same-class hits in sequence (raw windows of the replays)
    W = int(0.13 * SR); gap = np.zeros((int(0.35 * SR), 2)); seq = []; seqp = []
    hp = np.stack([band(x[:, c], 300, None) for c in (0, 1)], 1)
    for t in REPLAYS:
        a = int(t * SR) - int(0.014 * SR)
        seq += [fade(x[a:a + W]), gap]; seqp += [fade(hp[a:a + W]), gap]
    emit("06a_repeats_raw_in_sequence_extracted.wav", np.concatenate(seq), "extracted", "the 7 replays of the same percussive sample (0.014, 1.855, 2.463, 4.304, 4.911, 6.753, 7.361 s), 0.13 s each: bass changes between replays, the hit does not")
    emit("06b_repeats_above300_in_sequence_separated.wav", np.concatenate(seqp), "separated", "same 7 replays, above 300 Hz only: same sample, gain varies (4.911 and 7.361 are about 6 dB lower before RMS matching)")
    # 7 residual
    resid = mid - lo150 - band(perc, 150, None)
    emit("07_residual_separated.wav", resid, "separated", "mid minus bass band minus percussive stem above 150 Hz: what the two layers do not explain")
    # index
    os.makedirs(LISTEN, exist_ok=True)
    lines = ["# M23-1 listening index", "",
             "Generated by `python -m tools.m23_1.listen.build` (git-ignored outputs). Labels: **extracted** = cut from the track, **separated** = filtered or masked from the track, **synthesized** = rendered by our synth. All files are RMS-matched to %.2f; the gain applied is listed. Instrument names are hypotheses; none are assumed here." % TARGET_RMS, "",
             "Source: `scratch/marinas-lab/bgm80/sabgm_t0.wav`. Findings: `docs/research/m23-1-source-analysis.md`. Plots are in `plots/`.", "",
             "| file | label | what | gain |", "| --- | --- | --- | --- |"]
    for n, l, d, g in FILES:
        lines.append("| [%s](listen/%s) | %s | %s | x%.1f |" % (n, n, l, d, g))
    lines += ["", "## Plots", ""]
    json.dump([{"file": n, "label": l, "desc": d, "gain": g} for n, l, d, g in FILES], open(os.path.join(LISTEN, "files.json"), "w"), indent=1)
    open(os.path.join(LISTEN, "LISTEN.part.md"), "w").write("\n".join(lines) + "\n")
    print(len(FILES), "files")


if __name__ == "__main__":
    main()
