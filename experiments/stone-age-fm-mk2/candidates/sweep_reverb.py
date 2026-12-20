"""Round 5 sweep: more and better reverb around r4-08, less mud (cached, resumable, nohup-friendly).

    nohup uv run python -m candidates.sweep_reverb > scratch/sweep_reverb/run.log 2>&1 &

Base is r4-08: anchor + c11 voice layer, level fitted to the >1 kHz energy of the Demucs 'other'
stem, +6 dB, hall reverb rt60 2.5 s, wet 0.9. Swept: rt60, wet, pre-delay, high-pass on the reverb
send, high-pass on the layer, layer gain (+3/+6/+9 dB over the fit). Each cell is scored against the
original window: the ridge ear model (tools/ear_model.py; ranking only), plus three matches in dB
(0 = same as the original): high band in the note spans, energy in the gaps between notes above 1 kHz
(the tail), and the 150 to 500 Hz energy (mud). Composite = ear - 0.1 * (|hb| + |tail| + |mud|).
Cells append to scratch/sweep_reverb/cells.jsonl; finished cells are skipped. Timing goes to
scratch/sweep_reverb/timing.log. See docs/technical/reverb-sweep.md.
"""
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

from . import build as b
from . import space as sp

OUT = b.MK2 / "scratch" / "sweep_reverb"
RT60 = (2.0, 3.0, 4.0, 6.0)
WET = (0.9, 1.4)
PREDELAY = (0.0, 0.04)
SEND_HPF = (0, 300, 600)  # Hz, 0 = off
LAYER_HPF = (0, 250)
EXTRA_DB = (3.0, 6.0, 9.0)
CONTROL = dict(rt60=2.5, wet=0.9, predelay=0.0, send_hpf=0, layer_hpf=0, extra_db=6.0)  # r4-08
FM1_MAX_RT60 = 4.0  # the searched FM1 range; CC 6 decay (0 to 100) to seconds is not measured
W_MATCH = 0.1


def grid():
    keys = ("rt60", "wet", "predelay", "send_hpf", "layer_hpf", "extra_db")
    cells = [dict(zip(keys, v)) for v in itertools.product(RT60, WET, PREDELAY, SEND_HPF, LAYER_HPF, EXTRA_DB)]
    return [CONTROL] + cells


def key_of(c):
    return ",".join(f"{k}={c[k]}" for k in sorted(CONTROL))


def reproducible(c):
    """(label, reason). Unverified on hardware in every case.

    cc: reverb type/decay/mix CC 5 to 7 only. cc+filter: also needs the FM1 filter (CC 0 to 3, type
    high) as the layer high-pass; cutoff to Hz is unmeasured and it also cuts the dry layer.
    no: needs pre-delay, a send high-pass, or a decay beyond the searched FM1 range."""
    if c["predelay"] > 0:
        return "no", "pre-delay has no FM1 control"
    if c["send_hpf"] > 0:
        return "no", "high-pass on the reverb send only has no FM1 control"
    if c["rt60"] > FM1_MAX_RT60:
        return "no", "rt60 above the searched FM1 decay range (4 s); CC 6 maximum not measured"
    if c["layer_hpf"] > 0:
        return "cc+filter", "layer high-pass via FM1 filter CC 0 to 3 (type high); position relative to the reverb unknown"
    return "cc", "reverb CC 5 to 7"


def highpass(x, hz, sr=b.SR):
    if not hz:
        return x
    return sosfilt(butter(2, hz, "highpass", fs=sr, output="sos"), x)


def render_layer(dry, c, target, mask, sr=b.SR):
    """Layer (before the anchor is added) for cell c; level fitted on the high band, then extra_db."""
    x = highpass(dry, c["layer_hpf"], sr)
    rms = np.sqrt(np.mean(x ** 2)) + 1e-12
    ir = sp.reverb_ir(sr, c["rt60"], c["predelay"], 0.0)
    w0 = fftconvolve(x, ir)[:len(x)]
    w = fftconvolve(highpass(x, c["send_hpf"], sr), ir)[:len(x)]
    wet = x + w * (c["wet"] * rms / (np.sqrt(np.mean(w0 ** 2)) + 1e-12))  # normalised on the unfiltered tail
    return wet * sp.level_gain(wet, target, mask) * 10 ** (c["extra_db"] / 20)


def band_energy(x, lo, hi, sr=b.SR, mask=None):
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    spec[(f < lo) | (f >= hi)] = 0
    y = np.fft.irfft(spec, len(x))
    return float(np.sum((y if mask is None else y[mask]) ** 2)) + 1e-12


def db(a, b_):
    return float(10 * np.log10(a / b_))


def match_metrics(clip, orig, note_mask, gap_mask):
    """dB of clip vs original (0 = same). clip is already RMS-matched to orig."""
    return dict(
        hb_db=db(sp.hi_energy(clip, mask=note_mask), sp.hi_energy(orig, mask=note_mask)),
        tail_db=db(band_energy(clip, sp.HI_HZ, 1e9, mask=gap_mask), band_energy(orig, sp.HI_HZ, 1e9, mask=gap_mask)),
        mud_db=db(band_energy(clip, 150, 500), band_energy(orig, 150, 500)))


def composite(ear, m):
    return ear - W_MATCH * (abs(m["hb_db"]) + abs(m["tail_db"]) + abs(m["mud_db"]))


def load(path):
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            out[key_of(r["cell"])] = r
    return out


def run(ctx, cells, ear_score, path=OUT / "cells.jsonl", log=print, clock=time.monotonic):
    """ctx: dry, anchor, orig, target, mask (note spans + tail), notes_mask (no tail). Skips finished cells."""
    path.parent.mkdir(parents=True, exist_ok=True)
    done = load(path)
    todo = [c for c in cells if key_of(c) not in done]
    gap = ~ctx["notes_mask"]
    t0 = clock()
    log(f"sweep: {len(cells)} cells, {len(done)} cached, {len(todo)} to run")
    for i, c in enumerate(todo):
        clip = ctx["anchor"] + render_layer(ctx["dry"], c, ctx["target"], ctx["mask"])
        clip = b.match(clip, b.rms(ctx["orig"]))
        m = match_metrics(clip, ctx["orig"], ctx["notes_mask"], gap)
        ear = ear_score(clip, ctx["orig"])
        label, why = reproducible(c)
        row = dict(cell=c, ear=ear, **m, composite=composite(ear, m), fm1=label, fm1_note=why)
        with path.open("a") as f:
            f.write(json.dumps(row) + "\n")
        done[key_of(c)] = row
        if (i + 1) % 25 == 0:
            log(f"  {i + 1}/{len(todo)} cells, {clock() - t0:.0f} s")
    return sorted(done.values(), key=lambda r: -r["composite"]), clock() - t0


def context():
    from . import build_round4 as r4
    from . import search as s
    notes = r4.notes_high()
    r = s.Renderer(r4.SAMGIR)
    tmp = b.MK2 / "scratch" / "_o_sweep.wav"
    orig = b.window(b.decode_original(r4.SAMGIR / "upload" / "sabgm_t0.ogg", tmp))
    tmp.unlink()
    return dict(dry=r.layer(s.base_params(), notes), anchor=r.anchor, orig=orig, target=r4.stem_target(),
                mask=sp.note_mask(notes, b.N), notes_mask=sp.note_mask(notes, b.N, tail=0.0))


def ear_scorer():
    sys.path.insert(0, str(b.MK2 / "tools"))
    import ear_model as em
    model = json.loads(Path(em.MODEL_PATH).read_text())
    return lambda clip, orig: float(em.predict(model, em.vec(em.features(clip, orig))[None])[0])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = lambda: time.strftime("%Y-%m-%d %H:%M:%S")
    start = stamp()
    rows, wall = run(context(), grid(), ear_scorer(), log=lambda s: print(s, flush=True))
    ctl = next(r for r in rows if r["cell"] == CONTROL)
    with (OUT / "timing.log").open("a") as f:
        f.write(f"sweep_reverb start {start} end {stamp()} wall {wall:.0f} s cells {len(rows)}\n")
    print("control r4-08:", round(ctl["ear"], 2), round(ctl["composite"], 2))
    for r in rows[:10]:
        print(round(r["composite"], 2), round(r["ear"], 2), round(r["hb_db"], 1), round(r["tail_db"], 1),
              round(r["mud_db"], 1), r["fm1"], r["cell"])


if __name__ == "__main__":
    main()
