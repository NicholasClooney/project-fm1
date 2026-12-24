"""Write t1's drum note list: which voice plays on which 16th step, and how loud.

    python -I tools/t1_drums_transcribe.py <target.wav> <kit.json> <out notes.json> <out.mid>
                                           [--pattern pattern.json] [--bars 1-28] [--floor-db 30] [--write-kit]

The voices are fixed; only loudness is fitted. Two stages per run:

1. The low hand drum is one drum head: a new hit cuts the old one. A
   shortest-path search over the steps picks, below 215 Hz, the sequence of
   hits (plain, slow bend, swoop) and how long each is held. (When the
   pattern file lists all three, its steps are used instead.)
2. Every other voice may sound on the steps the pattern file allows it
   (t1_drums_onsets.py writes that file from the original's onsets), or on
   every step without one. A non-negative least squares fit of mel band
   energies, bar by bar, sets one loudness per voice and step; whatever stays
   more than --floor-db below that voice's loudest hit is dropped and the
   rest is fitted again. A key is released when its voice is struck again.

Loudness becomes MIDI velocity through the voices' velocity curve, with one
mixer gain per voice (--write-kit stores it in the kit); t1_drums_trim.py
then settles the mixer gains. See docs/research/t1-synth-drums.md.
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

NFFT, HOP = 2048, 256
TOP_VELOCITY = 118  # a voice's loudest hit lands here
MAX_HOLD = 8  # steps a low drum note is held when nothing cuts it
LOW_HZ = 215.0


def velocity_curve(emu):
    """dB of every velocity 1..127 against velocity 100, for carriers with KVS as rendered."""
    probe = dict(alg=32, fb=0, ops=[dict(lib.OP_OFF, ol=99)] + [dict(lib.OP_OFF) for _ in range(5)])
    voice = lib.voice_bytes(probe, kvs=rend.KVS)
    peak = [np.abs(lib.play(emu, voice, 60, v, 0.1, 0.1)[2000:4000]).max() for v in range(1, 128)]
    return 20 * np.log10(np.array(peak) / peak[99])


class Templates:
    """Mel magnitude of one note of a voice at velocity 100, placed at a sample position."""

    def __init__(self, player, frames):
        self.player, self.frames, self.cache = player, frames, {}

    def get(self, name, pos, gate):
        """(first frame, magnitudes[bands, frames]) of the note starting at sample pos."""
        pos = pos + self.player.offset(name)
        first = max(0, (pos - NFFT) // HOP + 1)
        key = (name, pos - first * HOP, round(gate, 4))
        if key not in self.cache:
            x = self.player.note(name, 100, gate)
            lead = key[1]
            if lead < 0:  # a voice placed before the start of the track loses its first samples
                x, lead = x[-lead:], 0
            buf = np.zeros(lead + len(x) + NFFT)
            buf[lead:lead + len(x)] = x
            self.cache[key] = np.sqrt(lib.melpow(buf, NFFT, HOP))
        mag = self.cache[key]
        return first, mag[:, :max(0, self.frames - first)]


def low_drum_path(target, tmpl, family, positions, rows, weight, penalty):
    """Shortest path over the steps: which low drum voice starts where, and how long it is held.

    cost of a note = weighted squared error of the best non-negative loudness
    for it over its own time span, plus the target's energy in any silence
    after MAX_HOLD steps, plus a fixed penalty per note.
    """
    n = len(positions)
    t = target[rows] * weight[rows, None]
    frame_of = [min(t.shape[1], max(0, int(round((p - NFFT / 2) / HOP)))) for p in positions] + [t.shape[1]]
    energy = np.concatenate([[0.0], np.cumsum((t ** 2).sum(0))])
    best = np.full(n + 1, np.inf)
    back = [None] * (n + 1)
    best[0] = 0.0
    for j in range(1, n + 1):
        # silence from step i to j with no note started at i
        for i in range(max(0, j - 1), j):
            c = best[i] + energy[frame_of[j]] - energy[frame_of[i]]
            if c < best[j]:
                best[j], back[j] = c, (i, None, 0.0, 0)
        for i in range(max(0, j - 2 * MAX_HOLD), j):
            if not np.isfinite(best[i]):
                continue
            hold = min(j - i, MAX_HOLD)
            end = positions[i + hold] if i + hold < n else positions[-1] + lib.SWING
            gate = (end - positions[i]) / lib.SR
            a, b = frame_of[i], frame_of[j]
            for name in family:
                first, mag = tmpl.get(name, positions[i], gate)
                m = np.zeros((t.shape[0], b - a))
                lo, hi = max(a, first), min(b, first + mag.shape[1])
                if hi > lo:
                    m[:, lo - a:hi - a] = (mag[rows] * weight[rows, None])[:, lo - first:hi - first]
                seg = t[:, a:b]
                gain = max(0.0, float((m * seg).sum() / ((m * m).sum() + 1e-20)))
                c = best[i] + float(((seg - gain * m) ** 2).sum()) + penalty
                if c < best[j]:
                    best[j], back[j] = c, (i, name, gain, hold)
    notes, j = [], n
    while j > 0:
        i, name, gain, hold = back[j]
        if name:
            notes.append((i, name, gain, hold))
        j = i
    return notes[::-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("kit")
    ap.add_argument("out_json")
    ap.add_argument("out_mid")
    ap.add_argument("--bars", default="1-28")
    ap.add_argument("--floor-db", type=float, default=30.0)
    ap.add_argument("--penalty", type=float, default=0.02)
    ap.add_argument("--min-match", type=float, default=0.0)
    ap.add_argument("--pattern", help="JSON: per voice, the bars and steps it may play on")
    ap.add_argument("--write-kit", action="store_true")
    ap.add_argument("--fm1-core")
    a = ap.parse_args()
    first_bar, last_bar = (int(v) for v in a.bars.split("-"))
    kit_path = Path(a.kit)
    kit = rend.load_kit(kit_path)
    for v in kit["voices"]:
        v["gain_db"] = 0.0  # fit against the voice as the simulator plays it; the mixer gain comes out below
    emu = lib.load_emu(a.fm1_core)
    player = rend.Player(emu, kit)
    y, _ = sf.read(a.target)
    mono = y.mean(1)[:lib.BARS * lib.BAR + lib.SR]
    target = np.sqrt(lib.melpow(mono, NFFT, HOP))
    frames = target.shape[1]
    weight = 1.0 / np.maximum(target.mean(1), target.mean(1).max() * 0.03)  # bands 30 dB down count no more than that
    tmpl = Templates(player, frames)
    family = [v["name"] for v in kit["voices"] if v.get("choke")]
    others = [v["name"] for v in kit["voices"] if not v.get("choke")]
    steps = [(bar, s) for bar in range(first_bar, last_bar + 1) for s in range(16)]
    positions = [lib.hit_pos(bar, s) for bar, s in steps]

    allowed = None
    if a.pattern:
        allowed = {}
        for voice, rules in json.loads(Path(a.pattern).read_text())["voices"].items():
            allowed[voice] = {(bar, s) for r in rules for bar in range(r["bars"][0], r["bars"][1] + 1)
                              for s in r["steps"][(bar - r["bars"][0]) % len(r["steps"])]}

    # stage 1: the low drum head
    held = []
    if family and allowed is not None and all(name in allowed for name in family):
        # the pattern file names the low drum hits: each is held until the next one
        hits = sorted((i, name) for i, bs in enumerate(steps) for name in family if bs in allowed[name])
        for k, (i, name) in enumerate(hits):
            stop = min(hits[k + 1][0] if k + 1 < len(hits) else len(steps), i + MAX_HOLD)
            end = positions[stop] if stop < len(positions) else positions[-1] + lib.SWING
            held.append(dict(index=i, voice=name, gate=(end - positions[i]) / lib.SR))
    elif family:
        # the path search sees only the stretch asked for
        lo_rows = lib.band_rows(NFFT, 20, LOW_HZ)
        clip = target.copy()
        clip[:, :max(0, int(round((positions[0] - NFFT / 2) / HOP)))] = 0
        total = float(((clip[lo_rows] * weight[lo_rows, None]) ** 2).sum())
        path = low_drum_path(clip, tmpl, family, positions, lo_rows, weight, a.penalty * total / len(positions))
        for i, name, gain, hold in path:
            end = positions[i + hold] if i + hold < len(positions) else positions[-1] + lib.SWING
            held.append(dict(index=i, voice=name, gate=(end - positions[i]) / lib.SR))

    # stage 2: loudness of every candidate, bar by bar
    def fit(candidates):
        """Loudness per candidate, and how well each fits what the others leave (cosine, 0..1).

        Fitted on band energies, not magnitudes: a voice whose shape differs from
        the hit then still carries the hit's energy instead of shrinking.
        """
        power, wide = target ** 2, weight ** 2
        gains = np.zeros(len(candidates))
        match = np.zeros(len(candidates))
        spill = np.zeros_like(target)
        for bar in range(first_bar, last_bar + 1):
            a0 = max(0, int(round(((bar - 1) * lib.BAR - NFFT / 2) / HOP)))
            b0 = min(frames, int(round((bar * lib.BAR - NFFT / 2) / HOP)))
            mine = [k for k, c in enumerate(candidates) if steps[c["index"]][0] == bar]
            if not mine:
                continue
            cols, full = [], []
            for k in mine:
                c = candidates[k]
                first, mag = tmpl.get(c["voice"], positions[c["index"]], c["gate"])
                m = np.zeros_like(target)
                m[:, first:first + mag.shape[1]] = mag ** 2
                full.append(m)
                cols.append((m[:, a0:b0] * wide[:, None]).ravel())
            rhs = (np.maximum(power[:, a0:b0] - spill[:, a0:b0], 0) * wide[:, None]).ravel()
            cols = np.array(cols).T
            sol, _ = nnls(cols, rhs, maxiter=20 * cols.shape[1])
            model = cols @ sol
            for n, (k, g, m) in enumerate(zip(mine, sol, full)):
                gains[k] = np.sqrt(g)
                spill[:, b0:] += g * m[:, b0:]
                rest = np.maximum(rhs - (model - g * cols[:, n]), 0)
                on = cols[:, n] > 0
                match[k] = float(cols[on, n] @ rest[on] / (np.linalg.norm(cols[on, n]) * np.linalg.norm(rest[on]) + 1e-20))
        return gains, match

    candidates = held + [dict(index=i, voice=name, gate=kit_gate(kit, name)) for i in range(len(steps)) for name in others]
    if allowed is not None:
        candidates = [c for c in candidates if c["voice"] not in allowed or steps[c["index"]] in allowed[c["voice"]]]
    def clip_gates(cands):
        """A key is released at the latest when the same voice is struck again."""
        last = {}
        for c in sorted(cands, key=lambda c: -c["index"]):
            if c["voice"] in last:
                c["gate"] = min(c["gate"], (positions[last[c["voice"]]] - positions[c["index"]]) / lib.SR)
            last[c["voice"]] = c["index"]

    for _ in range(3):  # drop the faint and the badly fitting, then fit the rest again
        clip_gates(candidates)
        gains, match = fit(candidates)
        top = {}
        for c, g in zip(candidates, gains):
            top[c["voice"]] = max(top.get(c["voice"], 0.0), g)
        keep = [c for c, g, q in zip(candidates, gains, match)
                if g > 0 and 20 * np.log10(g / top[c["voice"]]) > -a.floor_db and (q >= a.min_match or c in held)]
        if len(keep) == len(candidates):
            break
        candidates = keep
    keep = candidates
    clip_gates(keep)
    gains, match = fit(keep)

    # loudness to mixer gain and velocity
    curve = velocity_curve(emu)
    top = {}
    for c, g in zip(keep, gains):
        top[c["voice"]] = max(top.get(c["voice"], 0.0), g)
    notes = []
    for c, g, q in zip(keep, gains, match):
        if g <= 0:
            continue
        mixer = 20 * np.log10(top[c["voice"]]) - curve[TOP_VELOCITY - 1]
        velocity = int(np.argmin(np.abs(curve - (20 * np.log10(g) - mixer)))) + 1
        bar, s = steps[c["index"]]
        tick = (bar - 1) * 4 * lib.TICKS + lib.step_tick(s)
        ticks = max(1, int(round(c["gate"] * lib.SR / (lib.BAR / (4 * lib.TICKS)))))
        notes.append(dict(bar=bar, step=s, voice=c["voice"], velocity=velocity, level_db=round(20 * np.log10(g), 1),
                          tick=tick, ticks=ticks, gate=round(c["gate"], 4), match=round(float(q), 2)))
    for v in kit["voices"]:
        if v["name"] in top and top[v["name"]] > 0:
            v["gain_db"] = round(float(20 * np.log10(top[v["name"]]) - curve[TOP_VELOCITY - 1]), 2)
    rend.write_notes(a.out_mid, kit, notes)
    head = json.dumps(dict(track="sabgm_t1", bar_samples=lib.BAR, ticks_per_beat=lib.TICKS,
                           gains_db={v["name"]: v["gain_db"] for v in kit["voices"]}))
    lines = ",\n".join(json.dumps(n) for n in notes)  # one note per line
    Path(a.out_json).write_text(head[:-1] + ', "notes": [\n' + lines + "\n]}\n")
    if a.write_kit:
        raw = json.loads(kit_path.read_text())
        for v, fitted in zip(raw["voices"], kit["voices"]):
            v["gain_db"] = fitted["gain_db"]
        kit_path.write_text(json.dumps(raw, indent=1) + "\n")
    print(len(notes), "notes;", {v["name"]: sum(1 for n in notes if n["voice"] == v["name"]) for v in kit["voices"]})


def kit_gate(kit, name):
    """Seconds a free-ringing voice's key is held."""
    return next(v for v in kit["voices"] if v["name"] == name).get("gate", 0.25)


if __name__ == "__main__":
    main()
