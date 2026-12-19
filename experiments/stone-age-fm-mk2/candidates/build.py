"""Build the M28 calibration candidate set for the t0 window.

Run from experiments/stone-age-fm-mk2 (see docs/technical/candidates.md):
    <python with numpy+scipy> -m candidates.build [--samgir DIR] [--out DIR]

Everything is cut to one window (sample 647868 at 22050 Hz, 4.897 s), mono,
equal RMS. Audio goes to scratch/review/candidates/ (gitignored). The Samgir
zip comes from another agent and is data only: its scripts are never run.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
MK2 = HERE.parent
SR = 22050
START = 647868
SECONDS = 4.897
N = round(SECONDS * SR)
TICKS_PER_SEC = 3840 / (53989 / SR)  # Mix7.mid: 3840 ticks per bar, 98 BPM
VOICES = MK2.parent / "stone-age-fm" / "voices"


# ---- reading ---------------------------------------------------------------
def read_mono(path):
    sr, x = wavfile.read(path)
    assert sr == SR, (path, sr)
    x = x.astype(np.float64) / 32768.0
    return x.mean(1) if x.ndim == 2 else x


def window(x, start=START):
    seg = x[start:start + N]
    assert len(seg) == N, (len(seg), N)
    return seg


def decode_original(ogg, tmp):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ogg), "-ac", "1",
                    "-ar", str(SR), str(tmp)], check=True)
    return read_mono(tmp)


# ---- MIDI (copied from the Samgir V7 reader idea, read-only) -----------------
def midi_tracks(path):
    b = Path(path).read_bytes()
    i, out = 14, []
    while i < len(b):
        n = int.from_bytes(b[i + 4:i + 8], "big")
        out.append(b[i + 8:i + 8 + n])
        i += 8 + n
    return out


def midi_notes(track):
    """[(tick, key, dur_ticks, velocity)] from one raw track chunk."""
    it = iter(track)
    tick, held, last, notes = 0, {}, None, []

    def vlq():
        a = 0
        for v in it:
            a = 128 * a + v % 128
            if v < 128:
                return a

    while True:
        try:
            tick += vlq()
            m = next(it)
        except StopIteration:
            return notes
        if m == 255:
            meta = next(it)
            for _ in range(vlq()):
                next(it)
            if meta == 47:
                return notes
            continue
        if m < 128:
            k, m = m, last
        else:
            k = next(it)
            last = m
        if m >> 4 in (12, 13):
            continue
        v = next(it)
        if m >> 4 == 9 and v:
            held[k] = (tick, v)
        elif m >> 4 in (8, 9) and k in held:
            t, u = held.pop(k)
            notes.append((t, k, tick - t, u))


# ---- emu FM renders ----------------------------------------------------------
def emu_render(notes, voice, dur_scale, seconds, vel_scale=1.0):
    sys.path.insert(0, str(MK2.parents[1] / "lib" / "fm1-core"))
    import emu
    ev = []
    for t, k, d, v in notes:
        on = t / TICKS_PER_SEC
        ev.append((on, "on", k, max(1, min(127, int(v * vel_scale)))))
        ev.append((on + max(0.03, d / TICKS_PER_SEC * dur_scale), "off", k, 0))
    audio = emu.render([dict(voice=emu.load_voice(VOICES / voice if isinstance(voice, str) else voice), channel=0,
                             events=ev)], seconds + 0.5, sr=44100)
    mono = audio[:, 0].astype(np.float64)
    return resample_poly(mono, 1, 2)[:N]


def synth_drums(low, hands, seed):
    """Plain synthesised kick/tick on the Low/Hands trigger times (no source audio)."""
    rng = np.random.default_rng(seed)
    x = np.zeros(N)
    for t, _, _, v in low:
        i = round(t / TICKS_PER_SEC * SR)
        n = min(int(0.25 * SR), N - i)
        if n <= 0:
            continue
        tt = np.arange(n) / SR
        x[i:i + n] += np.sin(2 * np.pi * (45 * tt + 60 * (1 - np.exp(-30 * tt)) / 30)) \
            * np.exp(-tt * 14) * (v / 127) ** 2
    for t, _, _, v in hands:
        i = round(t / TICKS_PER_SEC * SR)
        n = min(int(0.06 * SR), N - i)
        if n <= 0:
            continue
        tt = np.arange(n) / SR
        x[i:i + n] += rng.standard_normal(n) * np.exp(-tt * 70) * (v / 127) ** 2 * 0.3
    return x


# ---- loudness ---------------------------------------------------------------
def rms(x):
    return float(np.sqrt(np.mean(x ** 2)))


def match(x, ref_rms):
    return x * (ref_rms / max(rms(x), 1e-9))


def finalize(clips, ref):
    """Equal RMS for all clips and the reference, shrunk together to avoid clipping."""
    target = rms(ref)
    scaled = {k: match(v, target) for k, v in clips.items()}
    peak = max(np.abs(v).max() for v in list(scaled.values()) + [match(ref, target)])
    k = min(1.0, 0.97 / peak)
    return {n: v * k for n, v in scaled.items()}, match(ref, target) * k, target * k


def write(path, x):
    wavfile.write(path, SR, np.round(np.clip(x, -1, 1) * 32767).astype(np.int16))


# ---- the set ----------------------------------------------------------------
def build(samgir, out):
    out.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / "_t0_22k.wav"
    orig = window(decode_original(samgir / "upload" / "sabgm_t0.ogg", tmp))
    tmp.unlink()
    v7 = {n: window(read_mono(samgir / "V7" / f"{n}.wav"), 0) for n in
          ("Air", "Dry", "Hands", "Low", "Mix7")}
    gm = {n: window(read_mono(samgir / "GM" / f"{n}.wav")) for n in
          ("Air", "Dry", "Flute", "Voice", "Bass", "Hands", "Samgir")}
    hybrid = read_mono(samgir / "GM" / "Hybrid.wav")[:N]

    air, dry = v7["Air"], v7["Dry"]
    gm_air = match(gm["Air"], rms(air))
    gm_dry = match(gm["Dry"], rms(dry))
    base = v7["Mix7"]
    drums = v7["Hands"] + v7["Low"]

    tracks = midi_tracks(samgir / "V7" / "Mix7.mid")
    notes = dict(zip(("Air", "Dry", "Hands", "Low"), (midi_notes(t) for t in tracks[1:5])))
    secs = SECONDS
    kit = synth_drums(notes["Low"], notes["Hands"], 1)

    def emu2(air_v, air_d, dry_v, dry_d, drum_gain=1.0):
        a = emu_render(notes["Air"], air_v, air_d, secs)
        d = emu_render(notes["Dry"], dry_v, dry_d, secs)
        return match(a, 1) * 0.6 + match(d, 1) * 0.4 + kit * 0.5 * drum_gain

    C = []  # (clip, kind, note, reference_only)
    C.append((base, "control", "V7 Mix7 as rendered: re-triggered samples cut from the original", True))
    C.append((gm["Samgir"], "control", "GM Samgir.wav: rejected failure control", False))
    C.append((hybrid, "control", "GM Hybrid: GM voices over old Mix7 drums and low", True))
    C.append((base - air + gm_air, "variant", "Mix7 with only Air swapped for GM Air (zip idea C)", True))
    C.append((base - dry + gm_dry, "variant", "Mix7 with only Dry swapped for GM Dry (zip idea D)", True))
    C.append((base - air, "variant", "Mix7 with Air removed", True))
    C.append((base - dry, "variant", "Mix7 with Dry removed", True))
    C.append((gm["Air"] + gm["Dry"] + gm["Flute"] + gm["Bass"], "variant",
              "GM stems Air+Dry+Flute+Bass, no drums, no source samples", False))
    C.append((emu2("pad.vced", 1.2, "lead.vced", 0.5), "emu", "emu: pad Air long, lead Dry short, dark-ish", False))
    C.append((emu2("lead.vced", 0.6, "battle-lead.vced", 0.3), "emu", "emu: bright short Air and Dry", False))
    C.append((emu2("organ-darker.vced", 1.5, "bass.vced", 1.0), "emu", "emu: dark organ Air, bass Dry, long", False))
    C.append((emu2("organ-reedier.vced", 0.9, "town-lead.vced", 0.4), "emu", "emu: reedy Air, short town-lead Dry", False))
    C.append((emu2("deep-organ.vced", 2.0, "pad.vced", 0.3, 0.0), "emu", "emu: deep organ + pad, no drums, very long Air", False))

    # M23 outputs cover 0-9.7 s of t0 (not this window): see docs, not included.
    clips, ref, target = finalize({f"c{i + 1:02d}": c[0] for i, c in enumerate(C)}, orig)
    cands = []
    for i, (_, kind, note, ro) in enumerate(C):
        cid = f"c{i + 1:02d}"
        write(out / f"{cid}.wav", clips[cid])
        cands.append(dict(id=cid, file=f"{cid}.wav", kind=kind, note=note, reference_only=ro))
    write(out / "original.wav", ref)
    manifest = dict(window=dict(start_sample=START, sr=SR, seconds=SECONDS),
                    reference=dict(file="original.wav"), candidates=cands,
                    loudness=dict(rms=round(target, 5),
                                  method="equal RMS over the window, common gain to avoid clipping"),
                    note="notes are hidden descriptions; the page shuffles labels")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    return manifest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--samgir", type=Path, default=MK2 / "scratch" / "samgir-agent")
    p.add_argument("--out", type=Path, default=MK2 / "scratch" / "review" / "candidates")
    a = p.parse_args()
    m = build(a.samgir, a.out)
    for c in m["candidates"]:
        print(c["id"], c["kind"], c["reference_only"], c["note"])


if __name__ == "__main__":
    main()
