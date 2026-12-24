"""Cut one hit per drum sound from the original and play the fitted FM voice after it, for listening.

    python -I tools/t1_drums_hits.py <sabgm_t1.wav at 44.1 kHz> <classes.json> <kit.json> <out folder> [--m4a]

Each sound gets one file: the original hit, then our voice, then both again.
A sound that never plays alone (`"alone": false` in the class) is cut through
its own band first, so the pair compares like with like; the index says so.
Our voice is set to the original's loudness inside the class's band. Also
writes README.md, an index of the pairs.

The output holds cuts of the game's recording: write it outside the
repository and never commit it.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_drums_lib as lib
import t1_drums_render as rend

PRE = 0.01  # seconds of the original kept before the grid position
GAP = 0.35  # silence between the two halves of a pair
FADE = 0.004


def band(x, lo, hi):
    sos = butter(4, [lo, min(hi, 0.45 * lib.SR)], btype="band", fs=lib.SR, output="sos")
    return sosfiltfilt(sos, x, axis=0)


def fade(x):
    n = int(FADE * lib.SR)
    x = x.copy()
    x[-n:] *= np.linspace(1, 0, n)[:, None]
    x[:n // 4] *= np.linspace(0, 1, n // 4)[:, None]
    return x


def main_peak(x, lo, hi):
    """Frequency of the strongest spectral peak of x between lo and hi."""
    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 16))
    freq = np.fft.rfftfreq(1 << 16, 1 / lib.SR)
    inside = (freq >= lo) & (freq <= hi)
    return float(freq[inside][np.argmax(spectrum[inside])])


def pair(mono_stereo, cls, player, seconds=None):
    """(original cut, our voice) as stereo arrays of one length, and the facts for the index."""
    hit = cls.get("listen", cls["hits"][0])
    lo, hi = hit.get("lo", cls["lo"]), hit.get("hi", cls["hi"])
    seconds = seconds or hit["len"]
    start = lib.hit_pos(hit["bar"], hit["step"]) - int(PRE * lib.SR)
    n = int((PRE + seconds) * lib.SR)
    original = mono_stereo[max(start, 0):start + n]
    alone = cls.get("alone", True)
    if not alone:
        original = band(original, lo, hi)
    name = cls["name"]
    # a cut drum head holds its key as long as the hit; the others ring free, as in the kit
    held = hit["len"] if cls.get("sustain") else player.voices[name].get("gate", 0.25)
    x = player.note(name, 100, hit.get("gate", held))
    at = int(PRE * lib.SR) + player.offset(name)
    ours = np.zeros(n)
    if at < 0:
        x, at = x[-at:], 0
    ours[at:at + len(x)] = x[:n - at]
    reference = band(original.mean(1), lo, hi)
    mine = band(ours, lo, hi)
    ours = ours * np.sqrt((reference ** 2).mean() / ((mine ** 2).mean() + 1e-20))
    pan = player.voices[name].get("pan", 0.0)
    ours = np.stack([ours * (1 + pan), ours * (1 - pan)], 1)
    facts = dict(name=name, label=cls.get("label", name), bar=hit["bar"], step=hit["step"], seconds=seconds,
                 alone=alone, lo=lo, hi=hi, peak_hz=round(main_peak(reference, lo, hi)),
                 ours_hz=round(main_peak(mine, lo, hi)), distance_db=player.voices[name]["params"].get("distance_db"))
    return fade(original), fade(ours), facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("classes")
    ap.add_argument("kit")
    ap.add_argument("out")
    ap.add_argument("--m4a", action="store_true", help="also write AAC 256 kbps with afconvert and remove the wav")
    ap.add_argument("--fm1-core")
    a = ap.parse_args()
    y, sr = sf.read(a.wav)
    assert sr == lib.SR, "resample the original to 44.1 kHz first"
    kit = rend.load_kit(a.kit)
    for v in kit["voices"]:
        v["gain_db"] = 0.0
    player = rend.Player(lib.load_emu(a.fm1_core), kit)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    gap = np.zeros((int(GAP * lib.SR), 2))
    rows = []
    known = {v["name"] for v in kit["voices"]}
    for number, cls in enumerate([c for c in json.loads(Path(a.classes).read_text())["classes"] if c["name"] in known and "voice" not in c], 1):
        original, ours, facts = pair(y, cls, player)
        peak = max(np.abs(original).max(), np.abs(ours).max(), 1e-9)
        scale = min(0.7 / peak, 8.0)  # quiet hits are raised, both halves alike
        clip = np.concatenate([gap[:4410], original, gap, ours, gap, gap, original, gap, ours, gap[:8820]]) * scale
        stem = f"{number:02d}_{facts['name']}"
        wav = out / f"{stem}.wav"
        sf.write(wav, clip, lib.SR, subtype="PCM_16")
        file = wav.name
        if a.m4a:
            m4a = wav.with_suffix(".m4a")
            subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "256000", str(wav), str(m4a)], check=True)
            wav.unlink()
            file = m4a.name
        rows.append(f"| {file} | {facts['label']} | {facts['peak_hz']} Hz (ours {facts['ours_hz']} Hz) | bar {facts['bar']}, "
                    f"step {facts['step'] + 1} of 16 | {'whole recording' if facts['alone'] else 'cut to %d-%d Hz, other sounds play with it' % (facts['lo'], facts['hi'])} "
                    f"| +{20 * np.log10(scale):.0f} dB | {facts['distance_db']} dB |")
    (out / "README.md").write_text(
        "# t1 drum hits: original, then our FM voice\n\n"
        "Each file plays the original hit, then our voice, then both again. Our voice is set to the original's loudness.\n"
        "The original cuts are listening aids from the game's recording: keep them out of Git.\n\n"
        "| File | Sound | Strongest pitch in its band | Cut from | Original is | Raised by | Fit distance |\n|---|---|---|---|---|---|---|\n"
        + "\n".join(rows) + "\n")
    print(len(rows), "pairs in", out)


if __name__ == "__main__":
    main()
