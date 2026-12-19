"""Compare basic-pitch transcriptions of the t0 stems with the V7 MIDI, and across the 11 oggs.

Usage (from experiments/stone-age-fm-mk2/): uv run python tools/crosscheck.py [--stems-dir DIR]

Needs scratch/stems/index.json (tools/transcribe_all.py). Writes scratch/crosscheck.{md,json}
and scratch/notes/<layer>_{transcribed,v7}[_full].json (see docs/technical/transcription-crosscheck.md).
All times are seconds from the window start (t0 29.38177 s) unless a function says otherwise.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import midi_io  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
STEMS = HERE / "scratch" / "stems"
V7_MIDI = HERE / "scratch" / "samgir-agent" / "V7" / "Mix7.mid"
WIN_START = 647868 / 22050  # s into t0
WIN_LEN = 107979 / 22050
V7_TRACKS = {"air": 1, "dry": 2, "hands": 3, "low": 4}
SPLIT = 66  # transcribed "other" notes at or above this midi go to air, below to dry
TOLS = (0.05, 0.08, 0.15)
HOP = 0.25


# ---- matching --------------------------------------------------------------
def match_count(est, ref, tol, same=lambda e, r: True, offset=0.0):
    """Greedy one-to-one match of est notes to ref notes: |onset diff| <= tol and same(e, r). Returns true positives."""
    used, tp = set(), 0
    for e in sorted(est, key=lambda n: n["start_s"]):
        best, bd = None, tol + 1e-9
        for j, r in enumerate(ref):
            d = abs(e["start_s"] + offset - r["start_s"])
            if j not in used and d < bd and same(e, r):
                best, bd = j, d
        if best is not None:
            used.add(best)
            tp += 1
    return tp


def prf(tp, n_est, n_ref):
    p = tp / n_est if n_est else 0.0
    r = tp / n_ref if n_ref else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def score(est, ref, tol, offset=0.0):
    """Onset-only, pitch-class and exact-pitch precision/recall/F1 as (p, r, f) triples."""
    out = {}
    for name, same in (("onset", lambda e, r: True),
                       ("pitch_class", lambda e, r: e["midi"] % 12 == r["midi"] % 12),
                       ("exact", lambda e, r: e["midi"] == r["midi"])):
        out[name] = prf(match_count(est, ref, tol, same, offset), len(est), len(ref))
    return out


def best_offset(est, ref, tol=0.08, span=0.15, step=0.01):
    """Global shift (s) of est that maximises onset matches, within +-span."""
    cands = np.arange(-span, span + 1e-9, step)
    counts = [match_count(est, ref, tol, offset=o) for o in cands]
    top = max(counts)
    return float(np.mean([o for o, c in zip(cands, counts) if c == top]))  # centre of the plateau


def in_window(notes, lo, hi):
    return [dict(n, start_s=n["start_s"] - lo) for n in notes if lo <= n["start_s"] < hi]


# ---- drums -----------------------------------------------------------------
def drum_onsets(x, sr, min_gap=0.06, k=3.0):
    """Spectral-flux onset times (s) of a mono signal."""
    from scipy.signal import stft
    _, t, z = stft(x, sr, nperseg=1024, noverlap=768)
    mag = np.log1p(30 * np.abs(z))
    flux = np.maximum(np.diff(mag, axis=1), 0).sum(0)
    thr = np.median(flux) + k * np.median(np.abs(flux - np.median(flux))) * 1.4826
    out, last = [], -1e9
    for i in range(1, len(flux) - 1):
        if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] > flux[i + 1] and t[i + 1] - last >= min_gap:
            out.append(float(t[i + 1]))
            last = t[i + 1]
    return out


def onset_notes(times):
    return [dict(start_s=t, dur_s=0.02, midi=0, vel=100) for t in times]


# ---- chroma and cross-ogg ---------------------------------------------------
def chroma(notes, seconds, hop=HOP):
    f = max(1, int(np.ceil(seconds / hop)))
    c = np.zeros((12, f))
    for n in notes:
        a = int(n["start_s"] / hop)
        b = int(max(n["start_s"] + n["dur_s"], n["start_s"] + 1e-3) / hop)
        c[n["midi"] % 12, a:min(b, f - 1) + 1] += n["vel"] / 127
    return c


def slide(template, target, shifts=range(12), exclude=None):
    """Cosine of the template (12 x T) with every placement in target (12 x F), best over pitch-class shifts.

    Returns (scores_untransposed, best_untransposed, best_any) where best_* = (score, frame, shift).
    exclude=(a, b) skips placements whose frames overlap [a, b)."""
    T, F = template.shape[1], target.shape[1]
    res = {}
    for sh in shifts:
        tm = np.roll(template, sh, axis=0)
        tn = np.linalg.norm(tm)
        s = np.full(max(F - T + 1, 0), np.nan)
        for i in range(len(s)):
            if exclude and i < exclude[1] and i + T > exclude[0]:
                continue
            w = target[:, i:i + T]
            d = np.linalg.norm(w) * tn
            s[i] = float((w * tm).sum() / d) if d > 0 else 0.0
        res[sh] = s
    def best(keys):
        top = (-1.0, -1, 0)
        for sh in keys:
            if len(res[sh]) and not np.all(np.isnan(res[sh])):
                i = int(np.nanargmax(res[sh]))
                if res[sh][i] > top[0]:
                    top = (float(res[sh][i]), i, sh)
        return top
    return res[0], best([0]), best(list(res))


# ---- IO --------------------------------------------------------------------
def load_stem_notes(folder, stem):
    notes = [n for ns in midi_io.read_notes(folder / "midi" / f"{stem}.mid").values() for n in ns]
    return sorted(notes, key=lambda n: n["start_s"])


def load_v7(path=V7_MIDI):
    tracks = midi_io.read_notes(path)
    return {name: tracks[i] for name, i in V7_TRACKS.items()}


def read_wav_mono(path):
    from scipy.io import wavfile
    sr, x = wavfile.read(path)
    if x.dtype.kind == "i":
        x = x.astype(np.float64) / float(np.iinfo(x.dtype).max + 1)
    else:
        x = x.astype(np.float64)
    return sr, (x.mean(1) if x.ndim == 2 else x)


def split_other(notes):
    return {"air": [n for n in notes if n["midi"] >= SPLIT], "dry": [n for n in notes if n["midi"] < SPLIT]}


def dump(path, notes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([{"start_s": round(n["start_s"], 4), "dur_s": round(n["dur_s"], 4),
                                 "midi": int(n["midi"]), "vel": int(n["vel"])} for n in notes], indent=1) + "\n")


# ---- report ----------------------------------------------------------------
def window_table(trans, v7, drums, spans):
    """Rows: (span, pair, tol, offset, stats) comparing transcribed layers with V7 tracks."""
    rows = []
    pairs = [("other>=66 vs V7 Air", trans["air"], v7["air"]),
             ("other<66 vs V7 Dry", trans["dry"], v7["dry"]),
             ("other(all) vs V7 Air+Dry", trans["air"] + trans["dry"], v7["air"] + v7["dry"]),
             ("bass vs V7 Dry", trans["bass"], v7["dry"]),
             ("drums onsets vs V7 Hands+Low", drums, v7["hands"] + v7["low"]),
             ("drums onsets vs V7 Low", drums, v7["low"])]
    for span_name, (lo, hi) in spans.items():
        for pair, est, ref in pairs:
            est = in_window(est, lo, hi)
            ref = in_window(ref, lo, hi)
            off = best_offset(est, ref) if est and ref else 0.0
            for tol in TOLS:
                rows.append(dict(span=span_name, pair=pair, tol=tol, n_est=len(est), n_ref=len(ref),
                                 offset=off, **{k: v for k, v in score(est, ref, tol).items()}))
    return rows


def fmt_prf(t):
    return f"{t[0]:.2f}/{t[1]:.2f}"


def window_markdown(rows):
    out = ["| span | pair | tol ms | est | ref | onset P/R | pitch-class P/R | exact P/R |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['span']} | {r['pair']} | {int(r['tol'] * 1000)} | {r['n_est']} | {r['n_ref']} | "
                   f"{fmt_prf(r['onset'])} | {fmt_prf(r['pitch_class'])} | {fmt_prf(r['exact'])} |")
    return "\n".join(out)


def cross_ogg(index, stems_dir, template_notes, seconds):
    rows = []
    for stem in ("bass", "other"):
        tmpl = chroma(template_notes[stem], seconds)
        for name in sorted(index):
            folder = stems_dir / index[name]
            notes = load_stem_notes(folder, stem)
            end = max((n["start_s"] + n["dur_s"] for n in notes), default=0.0)
            tgt = chroma(notes, end + seconds)
            excl = None
            if name == "sabgm_t0":
                a = int(WIN_START / HOP)
                excl = (a - 2, a + tmpl.shape[1] + 2)
            s0, b0, ba = slide(tmpl, tgt, exclude=excl)
            valid = s0[~np.isnan(s0)]
            rows.append(dict(stem=stem, ogg=name, notes=len(notes), best=b0[0], at_s=b0[1] * HOP,
                             median=float(np.median(valid)) if len(valid) else 0.0,
                             best_any=ba[0], any_shift=ba[2], any_at_s=ba[1] * HOP))
    return rows


def cross_markdown(rows):
    out = ["| stem | ogg | notes | best cos | at s | median cos | best with transposition | shift | at s |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['stem']} | {r['ogg']} | {r['notes']} | {r['best']:.2f} | {r['at_s']:.1f} | {r['median']:.2f} | "
                   f"{r['best_any']:.2f} | {r['any_shift']} | {r['any_at_s']:.1f} |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stems-dir", type=Path, default=STEMS)
    ap.add_argument("--out", type=Path, default=HERE / "scratch")
    a = ap.parse_args()
    index = json.loads((a.stems_dir / "index.json").read_text())
    folder = a.stems_dir / index["sabgm_t0"]
    v7 = load_v7()
    other = load_stem_notes(folder, "other")
    trans = dict(split_other(other), bass=load_stem_notes(folder, "bass"))
    sr, dx = read_wav_mono(folder / "stems" / "drums.wav")
    drums = onset_notes(drum_onsets(dx, sr))
    # transcribed times are s into t0; shift to the V7 clock (window start = V7 time 0)
    shifted = {k: [dict(n, start_s=n["start_s"] - WIN_START) for n in v] for k, v in trans.items()}
    drums_s = [dict(n, start_s=n["start_s"] - WIN_START) for n in drums]
    v7_end = max(n["start_s"] + n["dur_s"] for v in v7.values() for n in v)
    spans = {"window 4.9 s": (0.0, WIN_LEN), f"8 bars {v7_end:.1f} s": (0.0, v7_end)}
    rows = window_table(shifted, v7, [n for n in drums_s], spans)
    cross = cross_ogg(index, a.stems_dir, {"bass": [n for n in shifted["bass"] if 0 <= n["start_s"] < WIN_LEN],
                                           "other": [n for n in shifted["air"] + shifted["dry"] if 0 <= n["start_s"] < WIN_LEN]}, WIN_LEN)
    md = "## t0 window vs V7 MIDI\n\n" + window_markdown(rows) + "\n\n## t0 window material across the 11 oggs\n\n" + cross_markdown(cross) + "\n"
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "crosscheck.md").write_text(md)
    (a.out / "crosscheck.json").write_text(json.dumps(dict(window=rows, cross=cross), indent=1))
    notes = a.out / "notes"
    for layer in ("air", "dry", "bass"):
        dump(notes / f"{layer}_transcribed.json", in_window(shifted[layer], 0, WIN_LEN))
        dump(notes / f"{layer}_transcribed_full.json", in_window(shifted[layer], 0, v7_end))
    for layer in ("air", "dry", "hands", "low"):
        dump(notes / f"{layer}_v7.json", in_window(v7[layer], 0, WIN_LEN))
        dump(notes / f"{layer}_v7_full.json", v7[layer])
    print(md)


if __name__ == "__main__":
    main()
