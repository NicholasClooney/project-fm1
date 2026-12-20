"""Build averaged single-note timbre targets from repeated onsets across the 26 tracks.

    uv run python -m targets.build [--pitches 60-88] [--out scratch/targets/v1] [--min-corr 0.3]

Per pitch: candidate onsets from the Demucs `other` stem MIDI of every track (guesses, +-tens of ms), snippets cut from the
original stereo mix, aligned to the sample by whitened cross-correlation against an iterated median template, kept where the
correlation passes `min-corr`. Each track's members are averaged first (equal weight per track), the tracks are scaled to the
template and averaged in the STFT domain with a coherence mask. The t0 validation window is never used.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from targets import align

sys.path.insert(0, "tools")
import midi_io  # noqa: E402

SR = align.SR
# Inputs live in sibling worktrees of the M12 and M28-1 work; override with --music / --stems or these environment variables.
MUSIC = Path(os.environ.get("MK2_MUSIC_DIR", "../../../m12/scratch/music"))  # sabgm_*.ogg
STEMS = Path(os.environ.get("MK2_STEMS_DIR", "../../../m28-1-c/experiments/stone-age-fm-mk2/scratch/stems"))  # index.json + <hash>/midi/other.mid
CACHE = Path("scratch/targets/cache")
HELD_OUT = {"sabgm_t0": (647868, 647868 + 431912)}  # validation window (samples at 22050 Hz): never in a template
PRE = int(0.06 * SR)  # extra audio before the guessed onset in every snippet
CORE = int(0.6 * SR)  # length of a target note
LEAD = int(0.01 * SR)  # the aligned note starts this long before its onset
SOLO_CORR = 0.45  # a track with a single member needs at least this correlation
ACORE = int(0.12 * SR)  # the attack window used for alignment (a long window only matches inside one loop)
SEARCH = int(0.05 * SR)  # alignment searches +-SEARCH around the guess


def load_track(track):
    p = CACHE / f"{track}.npy"
    if not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(MUSIC / f"{track}.ogg"), "-f", "f32le", "-ar", str(SR), "-ac", "2", "-"])
        np.save(p, np.frombuffer(raw, np.float32).reshape(-1, 2))
    return np.load(p, mmap_mode="r")


def candidates(pitch, tracks):
    """[(track, onset_sample, vel)] from the `other` stem MIDI, outside the held-out windows."""
    idx = json.loads((STEMS / "index.json").read_text())
    out = []
    for t in tracks:
        notes = [n for lane in midi_io.read_notes(STEMS / idx[t] / "midi" / "other.mid").values() for n in lane]
        for n in notes:
            if n["midi"] != pitch:
                continue
            s = round(n["start_s"] * SR)
            lo, hi = HELD_OUT.get(t, (0, 0))
            if s - PRE < hi and s + CORE + PRE > lo and hi > lo:
                continue
            out.append((t, s, n["vel"]))
    return out


def cut(audio, s):
    a, b = s - PRE, s + CORE + PRE
    if a < 0 or b > len(audio):
        return None
    return np.array(audio[a:b])


def build_pitch(pitch, tracks, min_corr=0.3, min_tracks=3, audio=load_track, per_occurrence=False):
    """per_occurrence: every kept onset is its own equal-weight source (for a single-track target such as t0 loops)."""
    cand = candidates(pitch, tracks)
    snips, kept = [], []
    cache = {}
    for t, s, v in cand:
        cache.setdefault(t, audio(t))
        x = cut(cache[t], s)
        if x is not None:
            snips.append(x)
            kept.append((t, s, v))
    if len(snips) < 2:
        return None
    a0 = PRE - LEAD - SEARCH
    white = [align.whiten(x.mean(axis=1))[a0: a0 + ACORE + 2 * SEARCH] for x in snips]
    lags, corrs, members, ref = align.refine(white, SEARCH, ACORE, min_corr, groups=[k[0] for k in kept])
    null = null_corrs(ref, tracks, cache, audio, np.random.default_rng(pitch))
    floor = max(min_corr, float(np.percentile(null, 95)))
    members = corrs >= floor
    lags = lags - SEARCH  # now the shift in samples
    cores = [snips[i][PRE - LEAD + lags[i]: PRE - LEAD + lags[i] + CORE] for i in range(len(snips))]
    mono_t = np.median(np.stack([c.mean(axis=1) for c, m in zip(cores, members) if m]), axis=0) if members.any() else None
    if mono_t is None:
        return None
    per_track = {}
    for i in np.where(members)[0]:
        per_track.setdefault(kept[i][0], []).append(i)
    sources, prov = [], []
    for t, ids in sorted(per_track.items()):
        if len(ids) < 2 and corrs[ids[0]] < SOLO_CORR and not per_occurrence:
            continue  # one weak match is as noisy as chance but would weigh as much as a track with dozens
        norm = [align.unit_gain(cores[i], np.repeat(mono_t[:, None], 2, 1)) for i in ids]
        sources.extend(norm if per_occurrence else [align.robust_mean(np.stack(norm))])
        for i in ids:
            prov.append({"track": t, "onset_s": round(kept[i][1] / SR, 4), "lag_samples": int(lags[i]), "corr": round(float(corrs[i]), 3)})
    info = {"pitch": pitch, "null_p95": round(floor, 3), "candidates": len(cand), "usable": len(snips), "members": int(members.sum()), "tracks": len({q["track"] for q in prov}), "sources": prov}
    if len(sources) < max(min_tracks, 2):
        info["status"] = "low-support"
        wave = np.mean(sources, axis=0) if sources else None
        return (wave, info) if wave is not None else None
    wave, coh = align.coherence_average(sources)
    band = (np.fft.rfftfreq(512, 1 / SR) < 4000)
    info["status"] = "ok"
    info["f0_check"] = f0_check(pitch, wave)
    info["coherence_0_4k"] = round(float(coh[band].mean()), 3)
    return wave, info


def null_corrs(ref, tracks, cache, audio, rng, n=80):
    """Correlation of the template with random positions of the tracks: what a chance match scores."""
    out = []
    for t in rng.choice(tracks, n):
        cache.setdefault(t, audio(t))
        lo = HELD_OUT.get(t, (0, 0))[1] if t in HELD_OUT else PRE
        s = int(rng.integers(max(lo, PRE), len(cache[t]) - CORE - PRE))
        x = align.whiten(np.array(cache[t][s - PRE: s + CORE + PRE]).mean(axis=1))[PRE - LEAD - SEARCH: PRE - LEAD + ACORE + SEARCH]
        out.append(align.best_lag(ref, x, SEARCH)[1])
    return out


def f0_check(pitch, wave):
    """Share of the 0.05 to 0.35 s spectrum's energy within 4% of a multiple (1 to 8) of the note's f0: high for a clean pitched note."""
    seg = wave[int(0.05 * SR): int(0.35 * SR)].mean(axis=1) * np.hanning(int(0.3 * SR))
    sp = np.abs(np.fft.rfft(seg, 1 << 16)) ** 2
    fr = np.fft.rfftfreq(1 << 16, 1 / SR)
    f0 = 440 * 2 ** ((pitch - 69) / 12)
    near = np.zeros(len(fr), bool)
    for k in range(1, 9):
        near |= np.abs(fr - k * f0) < 0.04 * k * f0
    return round(float(sp[near & (fr < 6000)].sum() / (sp[fr < 6000].sum() + 1e-12)), 3)


def validate(pitch, wave, audio=load_track):
    """Correlation of the template with the held-out onsets of this pitch, against random held-out positions."""
    idx = json.loads((STEMS / "index.json").read_text())
    res = {}
    for t, (lo, hi) in HELD_OUT.items():
        a = audio(t)
        lo = max(lo, PRE)
        notes = [n for lane in midi_io.read_notes(STEMS / idx[t] / "midi" / "other.mid").values() for n in lane if n["midi"] == pitch]
        ons = [round(n["start_s"] * SR) for n in notes if lo <= round(n["start_s"] * SR) and round(n["start_s"] * SR) + CORE + PRE < hi]
        tmpl = align.whiten(wave.mean(axis=1))[LEAD: LEAD + ACORE]
        score = lambda s: align.best_lag(tmpl, align.whiten(np.array(a[s - PRE: s + CORE + PRE]).mean(axis=1))[PRE - LEAD - SEARCH: PRE - LEAD + ACORE + SEARCH], SEARCH)[1]
        real = [score(s) for s in ons]
        rng = np.random.default_rng(pitch)
        null = [score(int(s)) for s in rng.integers(lo, hi - CORE - PRE, 20) if all(abs(s - o) > SR // 5 for o in ons)]
        res[t] = {"n": len(real), "held_out_corr": round(float(np.median(real)), 3) if real else None, "null_corr": round(float(np.median(null)), 3) if null else None}
    return res


def grade(info):
    """good: a clean pitched note from at least 4 tracks (f0_check >= 0.4); weak: ok but unclear pitch or few tracks; none: low support."""
    if info.get("status") != "ok":
        return "none"
    return "good" if info["tracks"] >= 4 and (info.get("f0_check") or 0) >= 0.4 else "weak"


def write_wav(path, wave, peak=0.5):
    w = wave / (np.abs(wave).max() + 1e-9) * peak
    wavfile.write(str(path), SR, w.astype(np.float32))


def parse_range(s):
    a, _, b = s.partition("-")
    return range(int(a), int(b or a) + 1)


def main(argv=None):
    global MUSIC, STEMS
    ap = argparse.ArgumentParser()
    ap.add_argument("--pitches", default="55-88")
    ap.add_argument("--out", default="scratch/targets/v1")
    ap.add_argument("--min-corr", type=float, default=0.3)
    ap.add_argument("--music", help=f"folder with the 26 sabgm_*.ogg (default {MUSIC}, or $MK2_MUSIC_DIR)")
    ap.add_argument("--stems", help=f"folder with the Demucs/basic-pitch index.json and stem hashes (default {STEMS}, or $MK2_STEMS_DIR)")
    ap.add_argument("--only-track", help="build from this track alone, each onset an equal source (for example sabgm_t0)")
    a = ap.parse_args(argv)
    MUSIC, STEMS = Path(a.music or MUSIC), Path(a.stems or STEMS)
    tracks = [a.only_track] if a.only_track else sorted(json.loads((STEMS / "index.json").read_text()))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    index = {}
    for p in parse_range(a.pitches):
        r = build_pitch(p, tracks, a.min_corr, min_tracks=1 if a.only_track else 3, per_occurrence=bool(a.only_track))
        if r is None:
            print(f"midi {p}: no template", flush=True)
            continue
        wave, info = r
        info["validation"] = validate(p, wave)
        info["grade"] = grade(info)
        write_wav(out / f"note{p}.wav", wave)
        index[str(p)] = info
        v = info["validation"].get("sabgm_t0", {})
        print(f"midi {p}: {info['status']} cand {info['candidates']} members {info['members']} tracks {info['tracks']} coh {info.get('coherence_0_4k')} val {v.get('held_out_corr')} null {v.get('null_corr')} (n={v.get('n')})", flush=True)
    (out / "index.json").write_text(json.dumps({"sample_rate": SR, "channels": 2, "length_s": CORE / SR, "min_corr": a.min_corr, "notes": index}, indent=1))


if __name__ == "__main__":
    main()
