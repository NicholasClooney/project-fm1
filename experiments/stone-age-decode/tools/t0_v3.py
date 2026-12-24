"""t0 v3: parts, instruments and drum layer, rendered to a working folder.

Usage, from experiments/stone-age-decode (see docs/research/t0-v3.md):

    scratch/venv/bin/python -I tools/t0_v3.py render <lossless sabgm_t0.wav> <out dir>
    scratch/venv/bin/python -I tools/t0_v3.py notes t0/v3

`render` writes the full mix, one file per part, the drum layer and the echo
into <out dir>. Every file with the drum layer holds game audio: keep <out dir>
under scratch/. `notes` writes the note list (JSON) and the MIDI file, which
hold no audio.

The source is the game's lossless file (22050 Hz, 8-bit), resampled to 44.1 kHz
here. Each instrument's tone is fixed from single-note measurements; only the
`*_gain` and `*_send` settings in t0/v3/settings.json are set by the scoring
loop (tools/t0_v3_score.py).
"""
import json
import sys
from pathlib import Path

import numpy as np
import scipy.signal as ss
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import t0_v3_notes as NOTES  # noqa: E402

SR = 44100
BAR = 107980
BEAT = BAR / 4
NB = 29
N = NB * BAR
BPM = 60 * SR / BEAT
SETTINGS = HERE.parent / "t0" / "v3" / "settings.json"


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def pos(bar, beat):
    return int(round((bar - 1) * BAR + (beat - 1) * BEAT))


def load_original(path):
    """The lossless original at 44.1 kHz stereo, padded to N + 1 s, and its RMS."""
    x, sr = sf.read(path)
    if x.ndim == 1:
        x = np.column_stack([x, x])
    if sr == 22050:
        x = ss.resample(x, 2 * len(x), axis=0)   # exact: keeps everything up to 11.025 kHz
    elif sr != SR:
        raise SystemExit(f"{path}: expected 22050 or {SR} Hz, got {sr}")
    x = np.vstack([x, np.zeros((max(0, N + SR - len(x)), 2))])[: N + SR]
    ref = float(np.sqrt((x[:N].mean(1) ** 2).mean()))
    return x, ref


# ---------------------------------------------------------------- drum layer

def _xfade_put(dst, start, seg, fade):
    """Add `seg` at `start` with `fade` samples of fade in and out."""
    seg = seg.copy()
    ramp = np.linspace(0, 1, fade)[:, None]
    seg[:fade] *= ramp
    seg[-fade:] *= ramp[::-1]
    end = min(len(dst), start + len(seg))
    if start < 0:
        seg = seg[-start:]
        start = 0
    dst[start:end] += seg[: end - start]


def drum_layer(orig, P):
    """Percussion for all 29 bars, cut only from the original's bars 1 to 4.

    Bars 1 to 4 are the only bars with no pitched part and no whoops. The hand
    drums repeat them as a four-bar phrase. Three things differ later in the
    track and are rebuilt from the same four bars:

    - the shaker starts in bar 3, so bars that reuse bars 1 and 2 take the band
      above `shaker_split` Hz from bar 3;
    - from bar 13 the shaker also plays on every beat: the loud stroke of bar 3
      (beat 2.5, where bar 1 is silent above 4.5 kHz) is copied onto the beats;
    - the deep drum is a part of its own, so the layer is high-passed at
      `drum_hp` Hz when the settings ask for the synthesized deep drum.
    """
    f = int(0.004 * SR)
    split = P.get("shaker_split", 5000)
    sos_lo = ss.butter(6, split, "lp", fs=SR, output="sos")
    lo = ss.sosfiltfilt(sos_lo, orig, axis=0)
    hi = orig - lo
    out = np.zeros((N + SR, 2))
    for b in range(1, NB + 1):
        src = (b - 1) % 4 + 1 if b < NB else 1
        a = (src - 1) * BAR
        if b >= 5 and b < NB and src in (1, 2):
            seg = lo[a:a + BAR + f] + hi[2 * BAR:3 * BAR + f]
        else:
            seg = orig[a:a + BAR + f].copy()
        _xfade_put(out, (b - 1) * BAR, seg, f)
    # shaker strokes on the beat from bar 13: the loud stroke of bar 3, beat 2.5, two 16ths long,
    # above `stroke_split` Hz, with the band above `stroke_shelf` Hz turned down (measured tilt)
    seg = orig[pos(3, 2.5) - 2 * f: pos(3, 3.0) + 2 * f]
    hp = lambda x, fc: ss.sosfiltfilt(ss.butter(6, fc, "hp", fs=SR, output="sos"), x, axis=0)
    stroke = hp(seg, P.get("stroke_split", 2900)) - (1 - 10 ** (P.get("stroke_shelf_db", -4) / 20)) * hp(seg, P.get("stroke_shelf", 6500))
    stroke = stroke[f:-2 * f]
    for b in range(13, 29):
        gains = P.get("shaker_beat_db", [3, -1, 1, 0]) if b % 2 else P.get("shaker_beat_db_even", [2, -2, 1, -4])
        for k, g in enumerate(gains):
            _xfade_put(out, pos(b, 1 + k) - f, stroke * 10 ** (g / 20), f)
    if P.get("deep_drum_synth", False):
        sos = ss.butter(P.get("drum_hp_order", 6), P.get("drum_hp", 165), "hp", fs=SR, output="sos")
        out = ss.sosfiltfilt(sos, out, axis=0)
    return out


# ---------------------------------------------------------------- instruments
# Each returns a mono note whose strongest partial has unit amplitude; render()
# applies the note's level in dB re the track's RMS.

def lead(n, P):
    """Flute-like lead, unchanged from v2: 2nd overtone loudest, late vibrato."""
    d = n["len"] * BEAT / SR
    L = int((d + 0.25) * SR)
    t = np.arange(L) / SR
    f0 = hz(n["midi"]) * 2 ** (P.get("lead_tune", 4) / 1200)
    vd = P.get("lead_vib_delay", 0.58)
    vib = (P.get("lead_vib_depth", 30) * np.sin(2 * np.pi * P.get("lead_vib_rate", 4.8) * (t - vd))
           * np.clip((t - vd) / P.get("lead_vib_ramp", 0.15), 0, 1))
    cents = vib.copy()
    if n.get("fall"):
        cents += 100 * np.clip(1 - (t - n["fall"]) / 0.012, 0, 1)
    if n.get("from") is not None:
        cents += (n["from"] - n["midi"]) * 100 * np.clip(1 - t / P.get("lead_glide", 0.03), 0, 1)
    ph = 2 * np.pi * np.cumsum(f0 * 2 ** (cents / 1200)) / SR
    H = P["lead_h"].get(str(n["midi"]), P["lead_h"]["default"])
    y = np.zeros(L)
    for k, db in enumerate(H, 1):
        y += 10 ** (db / 20) * np.sin(k * ph + 0.7 * k)
    att = P.get("lead_att", 0.02) if n.get("from") is None else 0.004
    rel = P.get("lead_rel", 0.05)
    return y * np.minimum(1, t / att) * np.where(t > d, np.exp(-(t - d) / rel), 1.0)


def mallet(n, P):
    """Struck mallet: a nearly pure tone with a strike peak and a slow pulse.

    Fundamental plus a weak 2nd overtone; a 4th overtone sounds only in the
    strike. The level pulses from the strike on, faster on higher notes
    (`mal_pulse_per_khz` pulses a second per kHz of pitch, or the note's own
    measured `pulse`). The note fades by itself; `len` only says when it is
    damped. `h6` adds the 6th overtone heard as a high ring on bar 26's long C5.
    """
    f0 = hz(n["midi"]) * 2 ** (P.get("mal_tune", 4) / 1200)
    fade = n.get("fade", P.get("mal_fade", 18.0))
    d = n["len"] * BEAT / SR
    L = int((d + 0.12) * SR)
    t = np.arange(L) / SR
    y = np.sin(2 * np.pi * f0 * t)
    y += 10 ** (P.get("mal_h2", -18) / 20) * np.sin(2 * np.pi * 2 * f0 * t) * 10 ** (-fade * 0.5 * t / 20)
    y += 10 ** (P.get("mal_h4", -20) / 20) * np.sin(2 * np.pi * 4 * f0 * t) * 10 ** (-P.get("mal_h4_fade", 90) * t / 20)
    if n.get("h6") is not None:
        y += 10 ** (n["h6"] / 20) * np.sin(2 * np.pi * 6 * f0 * t) * np.clip(t / 0.3, 0, 1)
    depth = 10 ** (-P.get("mal_pulse_db", 11.0) / 20)          # trough level re peak
    rate = n.get("pulse", P.get("mal_pulse_per_khz", 4.4) * f0 / 1000)
    pulse = (1 + depth) / 2 + (1 - depth) / 2 * np.cos(2 * np.pi * rate * (t - P.get("mal_pulse_t0", 0.03)))
    strike = 1 + (10 ** (P.get("mal_strike_db", 2.0) / 20) - 1) * np.exp(-t / P.get("mal_strike_tau", 0.025))
    env = np.minimum(1, t / P.get("mal_att", 0.018)) * strike * pulse * 10 ** (-fade * t / 20)
    return y * env * np.where(t > d, np.exp(-(t - d) / P.get("mal_damp", 0.03)), 1.0)


def pluck(n, P):
    """Plucked string: overtones 1 to 7 strong, higher ones fade faster."""
    f0 = hz(n["midi"]) * 2 ** (P.get("plk_tune", 0) / 1200)
    fade = P.get("plk_fade", 15.0)
    H = P.get("plk_h_hi", P.get("plk_h")) if n["midi"] >= P.get("plk_hi_from", 72) else P.get("plk_h")
    d = n["len"] * BEAT / SR
    L = int((d + 0.15) * SR)
    t = np.arange(L) / SR
    y = np.zeros(L)
    for k, db in enumerate(H, 1):
        if k * f0 > 10500:
            break
        y += 10 ** (db / 20) * np.sin(2 * np.pi * k * f0 * t + 1.3 * k) * 10 ** (-fade * (1 + P.get("plk_fade_k", 0.35) * (k - 1)) * t / 20)
    env = np.minimum(1, t / P.get("plk_att", 0.003))
    return y * env * np.where(t > d, np.exp(-(t - d) / P.get("plk_damp", 0.04)), 1.0)


def deep(n, P):
    """Deep tuned drum: a low tone with an optional 2nd overtone and pitch bend.

    `hz` is the measured pitch (the drum is not tuned to the scale), `h2` the
    2nd overtone in dB re the fundamental, `rise` the bend in cents over the
    note's length (the off-beat strokes slide up).
    """
    f0 = n.get("hz", hz(n["midi"]))
    d = n["len"] * BEAT / SR
    L = int((d + 0.1) * SR)
    t = np.arange(L) / SR
    cents = -P.get("deep_slide", 60) * np.exp(-t / P.get("deep_slide_tau", 0.02)) + n.get("rise", 0) * np.clip(t / d, 0, 1.2) ** 2
    ph = 2 * np.pi * np.cumsum(f0 * 2 ** (cents / 1200)) / SR
    fade = n.get("fade", P.get("deep_fade", 45.0))
    y = np.sin(ph)
    if n.get("h2") is not None:
        y += 10 ** (n["h2"] / 20) * np.sin(2 * ph + 0.5) * 10 ** (-fade * P.get("deep_h2_fade", 0.3) * t / 20)
    env = np.minimum(1, t / P.get("deep_att", 0.012)) * 10 ** (-fade * t / 20)
    return y * env * np.where(t > d, np.exp(-(t - d) / P.get("deep_damp", 0.02)), 1.0)


INSTR = {"lead": lead, "mallet": mallet, "pluck": pluck, "deep": deep}
PARTS = [
    ("lead", "Flute-like lead"),
    ("mallet", "Struck mallet with a pulse"),
    ("pluck", "Plucked string, broken chords"),
    ("deep", "Deep tuned drum, the bass line"),
]


def reverb(x, rt=1.3, pre=0.018, lp=5000, seed=7):
    """The handover's echo (sl.reverb): filtered noise that fades over `rt` s."""
    rng = np.random.default_rng(seed)
    n = int(rt * 1.3 * SR)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for c in range(2):
        ir = rng.standard_normal(n) * 10 ** (-3 * t / rt)
        b, a = ss.butter(2, lp / (SR / 2))
        ir = ss.lfilter(b, a, ir)
        ir /= np.sqrt((ir ** 2).sum())
        y = ss.fftconvolve(x[:, c], ir)[: len(x)]
        out[int(pre * SR):, c] = y[: len(x) - int(pre * SR)]
    return out


def render(notes, P, ref, only=None):
    stems = {}
    for n in notes:
        part = n["part"]
        if only and part not in only:
            continue
        if part == "deep" and not P.get("deep_drum_synth", False):
            continue
        y = INSTR[part](n, P) * ref * 10 ** ((n["lvl"] + P.get(part + "_gain", 0)) / 20)
        s = pos(n["bar"], n["beat"])
        st = stems.setdefault(part, np.zeros((N + SR, 2)))
        e = min(N + SR, s + len(y))
        pan = n.get("pan", P.get(part + "_pan", 0.0))
        st[s:e, 0] += y[: e - s] * (1 - pan)
        st[s:e, 1] += y[: e - s] * (1 + pan)
    return stems


def mixdown(stems, P, drums):
    mix = drums.copy() if drums is not None else np.zeros((N + SR, 2))
    send = np.zeros((N + SR, 2))
    for k, s in stems.items():
        mix += s
        send += s * P.get(k + "_send", 0.0)
    rv = reverb(send, rt=P.get("rt", 1.3), lp=P.get("rv_lp", 5000), pre=P.get("rv_pre", 0.018))
    mix += rv
    th = 0.9
    a = np.abs(mix)
    mk = a > th
    mix[mk] = np.sign(mix[mk]) * (th + (0.999 - th) * np.tanh((a[mk] - th) / (0.999 - th)))
    return mix[:N], rv[:N]


def load_settings(path=SETTINGS):
    return json.loads(Path(path).read_text())


def build(original_path, P=None):
    """Return (mix, stems, drums, reverb, original, ref)."""
    P = P or load_settings()
    orig, ref = load_original(original_path)
    drums = drum_layer(orig, P)
    stems = render(NOTES.all_notes(), P, ref)
    mix, rv = mixdown(stems, P, drums)
    return mix, stems, drums[:N], rv, orig[:N], ref


def cmd_render(original_path, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    mix, stems, drums, rv, orig, _ = build(original_path)
    w = lambda name, x: sf.write(out / name, x, SR, subtype="PCM_16")
    w("t0_v3_full_mix.wav", mix)
    w("t0_v3_drums.wav", drums)
    w("t0_v3_reverb.wav", rv)
    w("t0_original.wav", orig)
    for k, s in stems.items():
        w(f"t0_v3_{k}.wav", s[:N])
    print("wrote", out, "parts:", ", ".join(stems))


NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
MIDI_PROGRAM = {"lead": 73, "mallet": 11, "pluck": 24, "deep": 117}
VEL = {"lead": (100, 2.0), "mallet": (104, 2.5), "pluck": (104, 2.5), "deep": (104, 2.5)}


def velocity(n):
    base, slope = VEL[n["part"]]
    return int(np.clip(round(base + slope * n["lvl"]), 10, 127))


def note_rows(part):
    rows = []
    for n in NOTES.all_notes():
        if n["part"] != part:
            continue
        s = pos(n["bar"], n["beat"])
        rows.append(dict(start=round(s / SR, 4), length=round(n["len"] * BEAT / SR, 4), pitch=n["midi"],
                         note=f"{NAMES[n['midi'] % 12]}{n['midi'] // 12 - 1}", loudness=velocity(n),
                         bar=int(s // BAR + 1), beat=round((s % BAR) / BEAT + 1, 3)))
    return sorted(rows, key=lambda r: r["start"])


def cmd_notes(out_dir):
    import mido
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    doc = dict(track="sabgm_t0", version="v3", sample_rate=SR, length_seconds=round(N / SR, 3), bpm=round(BPM, 2),
               beats_per_bar=4, bar_starts_seconds=[round(i * BAR / SR, 4) for i in range(NB + 1)],
               parts=[dict(id=pid, name=name, notes=note_rows(pid)) for pid, name in PARTS])
    (out / "t0_notes_v3.json").write_text(json.dumps(doc, indent=1) + "\n")
    mid = mido.MidiFile(type=1, ticks_per_beat=480)
    t0 = mido.MidiTrack()
    mid.tracks.append(t0)
    t0.append(mido.MetaMessage("track_name", name="Stone Age Online - sabgm_t0 v3 (transcription from audio)", time=0))
    t0.append(mido.MetaMessage("set_tempo", tempo=int(round(60e6 / BPM)), time=0))
    t0.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    for ch, (pid, name) in enumerate(PARTS):
        tr = mido.MidiTrack()
        mid.tracks.append(tr)
        tr.append(mido.MetaMessage("track_name", name=name, time=0))
        tr.append(mido.Message("program_change", channel=ch, program=MIDI_PROGRAM[pid], time=0))
        ev = []
        for n in NOTES.all_notes():
            if n["part"] != pid:
                continue
            a = int(round(((n["bar"] - 1) * 4 + n["beat"] - 1) * 480))
            b = a + max(20, int(round(n["len"] * 480)))
            ev.append((a, 1, n["midi"], velocity(n)))
            ev.append((b, 0, n["midi"], 0))
        ev.sort()
        last = 0
        for t, on, m, v in ev:
            tr.append(mido.Message("note_on" if on else "note_off", channel=ch, note=m, velocity=v, time=t - last))
            last = t
    mid.save(out / "sabgm_t0_transcription_v3.mid")
    print("wrote", out, {p["id"]: len(p["notes"]) for p in doc["parts"]})


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "render":
        cmd_render(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "notes":
        cmd_notes(sys.argv[2])
    else:
        raise SystemExit(__doc__)
