"""Extract t0's vocal-like whoops (bars 21 to 28) three ways and measure what leaks.

Usage, from experiments/stone-age-decode:

    scratch/venv/bin/python -I tools/t0_whoops_extract.py <lossless sabgm_t0.wav> STEMS_DIR V3_DIR OUT_DIR

STEMS_DIR is the Demucs htdemucs_6s folder for the lossless original brought to
44.1 kHz (vocals.wav, drums.wav). V3_DIR holds the t0 v3 listening files
(t0_v3_full_mix.wav, t0_v3_drum_layer_alone.wav, t0_v3_deep_alone.wav,
t0_v3_mallet_alone.wav), which serve as the model of everything that is not a
whoop. Writes wav, m4a
(afconvert, AAC 256 kbps), index.md and leak.json to OUT_DIR.

Every file written holds game audio: keep OUT_DIR out of Git.
See docs/research/t0-whoops-extract.md for the methods and the leak number.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter, uniform_filter
from scipy.signal import butter, resample_poly, sosfiltfilt, stft, istft

SR = 44100          # working rate; the original is 22050 Hz and is brought up 2x
BAR = 107980        # samples per bar at 44.1 kHz, 98.02 BPM
FIRST_BAR = 21      # the whoops start here (48.97 s)
N_BARS = 8          # bars 21 to 28
NFFT, HOP = 2048, 512

WHOOP_BAND = (550.0, 7600.0)   # lowest call 615 Hz, 8th partial of the highest 7.56 kHz
GATE_KEY_BAND = (600.0, 2000.0)
GATE_OPEN_DB = -16.0           # below the key's loudest moment
GATE_CLOSE_DB = -20.0
GATE_ATTACK, GATE_RELEASE = 0.004, 0.030
MASK_OVER = 2.0                # how much of the model's power is subtracted

LOW_HZ = 180.0                 # everything below is the deep drum
HIGH_BAND = (3000.0, 11000.0)  # shaker and the bright part of the hand drums
MID_BAND = (LOW_HZ, 3000.0)    # hand drum body

METHODS = [
    ("a_demucs_vocals", "a", "Demucs htdemucs_6s `vocals` stem, untouched."),
    ("b_demucs_band_gate", "b",
     "The same stem, band-limited to 550 Hz to 7.6 kHz and gated shut between calls."),
    ("c_demucs_minus_v3_model", "c",
     "The same stem and band limit, then every time-frequency cell is turned down by how much "
     "of the original v3's drums already explain there (v3's drum layer from bars 1 to 4 and its deep drum)."),
]


# ---------- signal helpers ----------

def band(x, lo, hi, sr=SR, order=6):
    """Zero-phase band limit; lo or hi may be None."""
    if lo and hi:
        sos = butter(order, [lo, hi], "bandpass", fs=sr, output="sos")
    elif lo:
        sos = butter(order, lo, "highpass", fs=sr, output="sos")
    else:
        sos = butter(order, hi, "lowpass", fs=sr, output="sos")
    return sosfiltfilt(sos, x, axis=0)


def spec(x):
    """STFT of a (samples, channels) array: complex (channels, bins, frames)."""
    return stft(x.T, fs=SR, nperseg=NFFT, noverlap=NFFT - HOP)[2]


def unspec(Z, n):
    y = istft(Z, fs=SR, nperseg=NFFT, noverlap=NFFT - HOP)[1].T
    return np.pad(y, ((0, max(0, n - len(y))), (0, 0)))[:n]


def power(x):
    """Power per (bin, frame), channels summed."""
    return (np.abs(spec(x)) ** 2).sum(0)


FREQS = np.fft.rfftfreq(NFFT, 1 / SR)


def rows(lo, hi):
    return (FREQS >= lo) & (FREQS < hi)


def db(ratio):
    return float(10 * np.log10(max(ratio, 1e-12)))


# ---------- the three methods ----------

def gate_gain(key, open_db=GATE_OPEN_DB, close_db=GATE_CLOSE_DB, sr=SR):
    """Gain curve (0 to 1) that opens while `key` (mono) is sounding."""
    win = int(0.010 * sr)
    env = np.sqrt(uniform_filter(key ** 2, win, mode="constant"))
    ref = np.percentile(env, 99.5) + 1e-12
    level = 20 * np.log10(env / ref + 1e-12)
    is_open = np.zeros(len(key), bool)
    state = False
    above, below = level > open_db, level < close_db
    # hysteresis, block by block (1 ms) to keep it fast
    step = max(1, int(0.001 * sr))
    for i in range(0, len(key), step):
        if not state and above[i:i + step].any():
            state = True
        elif state and below[i:i + step].all():
            state = False
        is_open[i:i + step] = state
    g = is_open.astype(float)
    # open early by the attack time, then smooth both edges
    g = maximum_filter(g, int(GATE_ATTACK * sr) * 2 + 1)
    a, r = int(GATE_ATTACK * sr), int(GATE_RELEASE * sr)
    out = np.empty_like(g)
    cur = 0.0
    up, down = 1.0 / max(a, 1), 1.0 / max(r, 1)
    for i, target in enumerate(g):
        cur = min(target, cur + up) if target > cur else max(target, cur - down)
        out[i] = cur
    return out


def method_a(vocals):
    return vocals.copy()


def method_b(vocals):
    y = band(vocals, *WHOOP_BAND)
    key = band(vocals.mean(1), *GATE_KEY_BAND)
    return y * gate_gain(key)[:, None]


def model_mask(original, model, over=MASK_OVER):
    """Per cell: the share of the original's power the model does not explain (0 to 1).

    The model's power is spread over +-2 frames and +-1 bin first, so a hit that
    lands a few milliseconds off still counts.
    """
    po = uniform_filter(power(original), (1, 3)) + 1e-12
    pm = maximum_filter(power(model), (3, 5))
    return np.clip(1.0 - over * pm / po, 0.0, 1.0)


def method_c(vocals, original, model):
    y = band(vocals, *WHOOP_BAND)
    mask = model_mask(original, model)
    return unspec(spec(y) * mask[None], len(y))


# ---------- leak measurement ----------

def two_bars(x, first):
    """Two bars from bar `first` of the cut (1 = bar 21)."""
    return x[(first - 1) * BAR:(first + 1) * BAR]


def onset_curve(p, lo, hi):
    """Rise of the band's level per frame, in dB, falls set to zero."""
    level = 10 * np.log10(p[rows(lo, hi)].sum(0) + 1e-9)
    return np.maximum(np.diff(level), 0.0)


def measure(ext, original, drum_models, mallet, model):
    """Leak figures for one extraction. All inputs: bars 21 to 28, same length.

    drum_models: two independent pictures of the drums in these bars, v3's drum
    layer (the original's bars 1 to 4) and the Demucs `drums` stem. A cell counts
    as a drum cell when a picture explains at least half of the original there;
    the figure reported is the worse of the two, so no method is judged only by
    the model it was built with. mallet and model are v3's mallet and full mix.
    """
    ext, original, mallet, model = (x[:N_BARS * BAR] for x in (ext, original, mallet, model))
    pe, po, pr = power(ext), power(original), power(model)
    sm = lambda p: uniform_filter(p, (3, 3))
    spo = sm(po)
    cell_sets = [sm(power(d[:N_BARS * BAR])) >= 0.5 * spo for d in drum_models]
    whoop_cells = (spo >= 10 * sm(pr)) & rows(*WHOOP_BAND)[:, None]

    def passed(lo, hi):
        """(energy passed, energy in the original) in drum cells, worse picture."""
        pairs = [(pe[c & rows(lo, hi)[:, None]].sum(), po[c & rows(lo, hi)[:, None]].sum()) for c in cell_sets]
        return max(pairs, key=lambda eo: eo[0] / (eo[1] + 1e-20))

    low = rows(0, LOW_HZ)
    low_e, low_o = pe[low].sum(), po[low].sum()
    hi_e, hi_o = passed(*HIGH_BAND)
    mid_e, mid_o = passed(*MID_BAND)
    who_e, who_o = pe[whoop_cells].sum(), po[whoop_cells].sum()

    # Mallet: only bars 25 to 26 have it, and bars 21 to 22 hold the same whoops
    # and the same drum bars. So the mallet is what its cells gain from 21-22 to 25-26.
    pm = power(two_bars(mallet, 5))
    foot = pm >= pm.max() * 10 ** -2.5
    with_mallet = power(two_bars(ext, 5))[foot].sum()
    without = power(two_bars(ext, 1))[foot].sum()
    mallet_e = max(with_mallet - without, 0.0)

    oe, od = onset_curve(pe, *HIGH_BAND), onset_curve(power(drum_models[0][:N_BARS * BAR]), *HIGH_BAND)
    onset = float(np.corrcoef(oe, od)[0, 1]) if oe.std() > 0 and od.std() > 0 else 0.0

    return dict(
        leak_db=round(db((low_e + hi_e + mid_e + mallet_e) / (who_e + 1e-20)), 1),
        deep_drum_db=round(db(low_e / (low_o + 1e-20)), 1),
        shaker_hand_3_11k_db=round(db(hi_e / (hi_o + 1e-20)), 1),
        hand_drum_body_db=round(db(mid_e / (mid_o + 1e-20)), 1),
        mallet_cells_change_db=round(db((with_mallet + 1e-20) / (without + 1e-20)), 1),
        onset_match=round(onset, 2),
        whoops_kept_db=round(db(who_e / (who_o + 1e-20)), 1),
    )


# ---------- files ----------

def load_original(path):
    """The lossless original (22050 Hz) at 44.1 kHz; nothing appears above 11.025 kHz."""
    x, sr = sf.read(path, always_2d=True)
    if sr == SR:
        return x
    if sr * 2 != SR:
        raise SystemExit(f"{path}: expected 22050 or 44100 Hz, got {sr}")
    return resample_poly(x, 2, 1, axis=0)


def load(path):
    x, sr = sf.read(path, always_2d=True)
    if sr != SR:
        raise SystemExit(f"{path}: expected {SR} Hz, got {sr}")
    return x


def cut(x):
    """Bar 21 to the end of bar 29 (the loop bar), zero-padded when the file is short."""
    s, e = (FIRST_BAR - 1) * BAR, (FIRST_BAR + N_BARS) * BAR
    x = np.pad(x, ((0, max(0, e - len(x))), (0, 0)))
    return x[s:e]


def edges(x, n=441):
    x = x.copy()
    ramp = np.linspace(0, 1, n)[:, None]
    x[:n] *= ramp
    x[-n:] *= ramp[::-1]
    return x


def to_m4a(wav44, m4a):
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "256000", str(wav44), str(m4a)], check=True)


def write_pair(out, name, x, convert, native_rate=True):
    """wav at the original's 22050 Hz (or 44.1 kHz for mixes with v3) and an m4a.

    AAC at 256 kbps needs 44.1 kHz, so the m4a is always made from a 44.1 kHz
    copy that holds nothing above 11.025 kHz when the wav is at 22050 Hz.
    """
    x = edges(x)
    peak = np.abs(x).max()
    if peak > 0.999:
        x = x * (0.999 / peak)
    wav = out / f"{name}.wav"
    tmp = out / f".{name}.44k.wav"
    if native_rate:
        half = resample_poly(x, 1, 2, axis=0)
        sf.write(wav, half, SR // 2, subtype="PCM_16")
        sf.write(tmp, resample_poly(half, 2, 1, axis=0), SR, subtype="PCM_16")
    else:
        sf.write(wav, x, SR, subtype="PCM_16")
        sf.write(tmp, x, SR, subtype="PCM_16")
    convert(tmp, out / f"{name}.m4a")
    tmp.unlink(missing_ok=True)


def fmt(v):
    return "n/a" if v is None else f"{v:+.1f} dB"


def index_md(results, best, files):
    lines = [
        "# t0 whoops, extracted from the original",
        "",
        "Bar 21 to the end (0:48.97 to 1:11.0 of `sabgm_t0`), the vocal-like whoops pulled out of the",
        "lossless original three ways. The last 2.4 s of each file are bar 29, the loop bar, where the",
        "last call rings out. All of it is game audio: local only.",
        "",
        "wav files of the whoops are at the original's 22050 Hz; nothing is added above 11.025 kHz.",
        "The m4a copies and the two files that involve v3 are at 44.1 kHz.",
        "",
        "## Files",
        "",
    ]
    lines += [f"- `{name}`: {text}" for name, text in files]
    lines += [
        "",
        "## Leak",
        "",
        "**Leak** is the one number per method: the level of what is left of the drums and the mallet,",
        "against the level of the whoops in the same file. Lower is cleaner. The other columns say how",
        "much of each sound gets through, against its level in the original (0 dB = all of it).",
        "",
        "| Method | Leak | Deep drum, below 180 Hz | Shaker and hand drums, 3 to 11 kHz | Hand drum body, 180 Hz to 3 kHz | Mallet cells, bars 25 to 26 against 21 to 22 | Onset match to the drum pattern | Whoops kept |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, r in results.items():
        name = "original, for scale" if key == "original" else key
        mark = " (cleanest)" if key == best else ""
        lines.append(
            f"| {name}{mark} | **{fmt(r['leak_db'])}** | {fmt(r['deep_drum_db'])} | {fmt(r['shaker_hand_3_11k_db'])} | "
            f"{fmt(r['hand_drum_body_db'])} | {fmt(r['mallet_cells_change_db'])} | {r['onset_match']:.2f} | {fmt(r['whoops_kept_db'])} |")
    lines += [
        "",
        "Onset match: how well the rises of the file's 3 to 11 kHz level line up with the drum",
        "pattern's (1 = the drum pattern itself, 0 = no relation).",
        "",
        "Mallet cells: the level where the mallet's notes sit, bars 25 to 26 against bars 21 to 22",
        "(same whoops, same drum bars, no mallet). Above 0 dB the mallet leaks; below 0 dB the method",
        "took whoop sound away with the mallet.",
        "",
        "Drum cells are the places where either v3's drum layer or the Demucs drums stem explains at",
        "least half of the original; each figure is the worse of the two pictures. Method c still",
        "cleans with v3 as its model, so its drum columns may flatter it. The ear decides.",
        "",
        "## What to listen for",
        "",
        "- **Shaker hiss and ticks** between and under the calls, clearest in a: a `tss` on the off-beats.",
        "- **Hand drum thumps and slaps** under the calls. The gate in b removes them between calls, not under them.",
        "- **Deep drum**: a low thud. Needs headphones or big speakers.",
        "- **Mallet in bars 25 and 26** (0:09.8 to 0:14.7 of each file): a steady pure note behind the whoops.",
        "- **Damage to the whoops themselves**: b can clip the start or tail of a call (gate), c can sound",
        "  hollow or watery where it turned cells down. Compare the chattering group in every second bar.",
        "- **8-bit hiss** of the original between calls in a and c; b's gate cuts it, which can sound",
        "  unnaturally dead.",
        "- In the `v3_with_whoops` file: do the whoops sit in v3 the way they do in the original, and do",
        "  the drums get louder or smeared where leaked drums double v3's own?",
        "",
    ]
    return "\n".join(lines)


def main(original_path, stems_dir, v3_dir, out_dir, convert=to_m4a):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stems_dir, v3_dir = Path(stems_dir), Path(v3_dir)
    full = load_original(original_path)
    original = cut(full)
    vocals = cut(load(stems_dir / "vocals.wav"))
    v3 = cut(load(v3_dir / "t0_v3_full_mix.wav"))
    drum_models = [cut(load(v3_dir / "t0_v3_drum_layer_alone.wav")), cut(load(stems_dir / "drums.wav"))]
    mallet = cut(load(v3_dir / "t0_v3_mallet_alone.wav"))

    extracted = {
        "a": method_a(vocals),
        "b": method_b(vocals),
        "c": method_c(vocals, original, v3 - mallet),
    }
    results = {"original": measure(original, original, drum_models, mallet, v3)}
    for key, x in extracted.items():
        results[key] = measure(x, original, drum_models, mallet, v3)
    best = min(extracted, key=lambda k: results[k]["leak_db"])

    files = [("original_bars21-28", "the original, for comparison.")]
    write_pair(out, "original_bars21-28", original, convert)
    for name, key, text in METHODS:
        write_pair(out, f"{name}_whoops_alone", extracted[key], convert)
        files.append((f"{name}_whoops_alone", f"method {key}. {text}"))
    best_name = next(n for n, k, _ in METHODS if k == best)
    mix_name = f"v3_bars21-28_with_whoops_{best_name}"
    write_pair(out, mix_name, v3 + extracted[best], convert, native_rate=False)
    files.append((mix_name, f"t0 v3 with the whoops of method {best} added as extracted, no gain (44.1 kHz)."))
    write_pair(out, "v3_bars21-28_without_whoops", v3, convert, native_rate=False)
    files.append(("v3_bars21-28_without_whoops", "t0 v3 as it is, same bars (44.1 kHz)."))

    (out / "leak.json").write_text(json.dumps(dict(best=best, methods=results), indent=1) + "\n")
    (out / "index.md").write_text(index_md(results, best, files))
    for key, r in results.items():
        print(key, json.dumps(r))
    print("cleanest:", best)
    return results, best


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
