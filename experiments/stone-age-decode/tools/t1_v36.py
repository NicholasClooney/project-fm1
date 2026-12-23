"""t1 v3.6: one low voice plays the keyboard part and the 16 bar-start bass notes.

v3.5 played the bar-start bass notes (low E in bars 5-13, 15, 17, 19; low G in
bars 14, 16, 18, 20) on an FM1 voice. Measured against the original they are
the low keyboard voice itself, bent up into pitch. v3.6 moves them onto that
voice: its low D overtone table transposed, a slow wide slide per pitch, and
one fitted level per pitch. Everything else is v3.5 unchanged.
See docs/research/t1-v3.6.md.

    python -I tools/t1_v36.py build                       # settings/v36.json and both MIDI files, from the v3.5 files
    python -I tools/t1_v36.py fit <original t1.wav>       # re-measure the two levels (prints them, writes nothing)
    python -I tools/t1_v36.py render <drums4.wav> <out.wav> [--stems]
    python -I tools/t1_v36.py review <out.wav> <original t1.wav> <export folder>

`render` and `review` write game audio (the drum layer is cut from the
original): keep their output under scratch/. `render`, `fit` and `review`
import handover/scripts/sl.py, which is used unchanged.
"""
import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

import mido
import numpy as np

HERE = Path(__file__).resolve().parent.parent
V35_FIT = HERE / "handover/settings/v35.json"
V35_MID = HERE / "handover/midi/t1_notes13.mid"
V36_FIT = HERE / "settings/v36.json"
V36_MID = HERE / "midi/t1_notes14.mid"
V36_DELIVERED = HERE / "midi/delivered/sabgm_t1_transcription_v3_6.mid"

SR = 44100
BAR = 105808  # samples per bar of t1 (100.03 BPM)
BARS = 28
TICKS_PER_BAR = 1920
CHANNELS = (0, 1, 2, 3, 8)  # the parts the fit's loudness list covers
BASS, LOW = 0, 8  # MIDI channels of v3.5's bass and of the low keyboard part
UNIT = 0.20  # amplitude of a low-part note at velocity 100, as in sl.base_amp
TABLE = "38"  # the low D entry of key_tab: the overtone table the slide notes use

# Measured on the original (see the research doc). `from` is where the pitch
# starts, in semitones against the note; `seconds` is the time constant of an
# exponential slide or the length of a straight one. Not fitted.
SLIDES = {
    40: dict(shape="exp", semitones=-4.0, seconds=0.07),
    43: dict(shape="lin", semitones=-6.5, seconds=0.21),
}
# The only fitted values: loudness of the slide notes per pitch, as a factor on
# a keyboard note of velocity 100 (`fit` re-measures them).
# In dB against a full-level table, before the keyboard part's own key_gain:
# E2 +1.63, G2 +1.33.
LEVELS = {40: 1.9063, 43: 1.8421}
# Level of the whole mix, in dB. v3.5's mix peaks at 0.849. With the slide notes
# the same mix peaks at 0.997 (bar 16, the low G on a drum hit), still under the
# 0.999 where v3.5's soft limiter starts to act, so no change is needed and
# every other part stays sample for sample what v3.5 plays. `render` fails
# when the limiter acts: lower this value then, never the tone.
MIX_GAIN_DB = 0.0
BEND_RANGE = 12  # semitones, set on the low part's channel in the MIDI files
BEND_STEP = 8  # ticks between pitch bend messages (10 ms)

LOW_TRACK_NAME = ("Low part (one keyboard voice: bar-start notes slide up into pitch, "
                  "bass run, short low D, long low G)")


def is_slide_note(channel, pitch, tick):
    """The 16 bar-start notes: low E, and low G within 200 ticks of a bar start."""
    return channel == LOW and (pitch == 40 or (pitch == 43 and tick % TICKS_PER_BAR < 200))


def was_bar_start_bass(channel, pitch, tick):
    """The same notes where v3.5 keeps them, on the bass channel."""
    return channel == BASS and (pitch == 40 or (pitch == 43 and tick % TICKS_PER_BAR < 200))


def slide_semitones(pitch, t):
    """Pitch offset of a slide note, t seconds after its start."""
    s = SLIDES[pitch]
    t = np.asarray(t, dtype=float)
    if s["shape"] == "exp":
        return s["semitones"] * np.exp(-t / s["seconds"])
    return s["semitones"] * np.clip(1 - t / s["seconds"], 0, 1)


def slide_note(pitch, seconds, table, release):
    """One slide note at unit level, mono: the keyboard table at `pitch` with the slow slide."""
    f0 = 440 * 2 ** ((pitch - 69) / 12)
    n = int((seconds + 0.3) * SR)
    t = np.arange(n) / SR
    phase = 2 * np.pi * np.cumsum(f0 * 2 ** (slide_semitones(pitch, t) / 12)) / SR
    x = np.zeros(n)
    for h, (db, decay) in enumerate(zip(table["h"], table["dec"]), 1):
        x += 10 ** (db / 20) * np.sin(h * phase) * 10 ** (-decay * t / 20)
    x *= np.minimum(1, t / table["att"]) * np.where(t > seconds, np.exp(-(t - seconds) / release), 1.0)
    return UNIT * x


# ---- MIDI

def absolute(track):
    """(tick, message) pairs of a track."""
    tick, out = 0, []
    for msg in track:
        tick += msg.time
        out.append((tick, msg))
    return out


def to_track(events):
    """A track from (tick, message) pairs. At one tick: note offs, then controllers and bends, then note ons."""
    def rank(msg):
        if msg.type == "end_of_track":
            return 3
        if msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
            return 0
        return 2 if msg.type == "note_on" else 1
    track, now = mido.MidiTrack(), 0
    for _, (tick, msg) in sorted(enumerate(events), key=lambda e: (e[1][0], rank(e[1][1]), e[0])):
        track.append(msg.copy(time=tick - now))
        now = tick
    return track


def note_pairs(events):
    """(start tick, end tick, pitch, velocity) of every note in (tick, message) pairs."""
    held, out = {}, []
    for tick, msg in events:
        if msg.type == "note_on" and msg.velocity > 0:
            held[msg.note] = (tick, msg.velocity)
        elif msg.type in ("note_off", "note_on") and msg.note in held:
            start, velocity = held.pop(msg.note)
            out.append((start, tick, msg.note, velocity))
    return out


def bend_events(pitch, start, end, seconds_per_tick):
    """Pitch bend messages that draw the slide of one note, ending at zero bend."""
    out = []
    for tick in range(start, end, BEND_STEP):
        semis = float(slide_semitones(pitch, (tick - start) * seconds_per_tick))
        value = int(round(semis / BEND_RANGE * 8192))
        if value == 0:
            break
        out.append((tick, mido.Message("pitchwheel", channel=LOW, pitch=max(value, -8192))))
    out.append((min(end, (out[-1][0] if out else start) + BEND_STEP), mido.Message("pitchwheel", channel=LOW, pitch=0)))
    return out


def one_low_part(mid):
    """Move the bar-start bass notes onto the low keyboard part and drop the bass track.

    Returns the new file and {(channel, tick, pitch) in the old file: the same in the new one}
    for the moved notes. A moved low G starts at the bar start (v3.5 had it 60 ticks in,
    75 ms late against the measured start of its slide) and keeps its end. Moved notes get
    velocity 100: their loudness is the fitted level alone.
    """
    seconds_per_tick = BAR / SR / (4 * mid.ticks_per_beat)
    out = mido.MidiFile(type=mid.type, ticks_per_beat=mid.ticks_per_beat)
    moved, extra = {}, []
    for track in mid.tracks:
        events = absolute(track)
        if not any(was_bar_start_bass(BASS, p, s) for s, _, p, _ in note_pairs(
                [(t, m) for t, m in events if getattr(m, "channel", None) == BASS])):
            continue
        for start, end, pitch, _ in note_pairs(events):
            if not was_bar_start_bass(BASS, pitch, start):
                raise ValueError(f"bass track holds a note v3.5 does not play on the FM1 voice: tick {start}")
            new_start = start - start % TICKS_PER_BAR
            moved[(BASS, start, pitch)] = (LOW, new_start, pitch)
            extra.append((new_start, mido.Message("note_on", channel=LOW, note=pitch, velocity=100)))
            extra.append((end, mido.Message("note_off", channel=LOW, note=pitch, velocity=0)))
            extra += bend_events(pitch, new_start, end, seconds_per_tick)
    if not moved:
        raise ValueError("no bar-start bass notes found")
    for track in mid.tracks:
        events = absolute(track)
        channels = {m.channel for _, m in events if hasattr(m, "channel")}
        if channels == {BASS}:
            continue
        if LOW in channels:
            events = [(t, m.copy(name=LOW_TRACK_NAME) if m.type == "track_name" else m) for t, m in events]
            ranged = any(m.type == "control_change" and m.control == 6 and m.value == BEND_RANGE for _, m in events)
            setup = [] if ranged else [(0, mido.Message("control_change", channel=LOW, control=c, value=v))
                                       for c, v in ((101, 0), (100, 0), (6, BEND_RANGE), (38, 0))]
            body = [(t, m) for t, m in events if m.type != "end_of_track"]
            first_note = next(i for i, (_, m) in enumerate(body) if m.type == "note_on")
            events = body[:first_note] + setup + body[first_note:] + extra
            events.append((max(t for t, _ in events), mido.MetaMessage("end_of_track")))
            out.tracks.append(to_track(events))
        else:
            out.tracks.append(track)
    return out, moved


def read_notes(mid):
    """Every note the loudness list covers, in the list's order (start, channel, pitch), as sl.read_notes does."""
    spt = BAR / (4 * mid.ticks_per_beat)
    notes = []
    for track in mid.tracks:
        events = absolute(track)
        for channel in CHANNELS:
            for start, end, pitch, velocity in note_pairs([(t, m) for t, m in events if getattr(m, "channel", None) == channel]):
                notes.append(dict(ch=channel, tick=start, s=int(round(start * spt)), d=(end - start) * spt / SR, n=pitch, v=velocity))
    return sorted(notes, key=lambda x: (x["s"], x["ch"], x["n"]))


def with_velocities(mid, gains):
    """The delivered MIDI: fitted loudness written into the velocities, as handover export_version.py does."""
    notes = read_notes(mid)
    if len(notes) != len(gains):
        raise ValueError(f"{len(gains)} loudness values for {len(notes)} notes")
    power = {0: 1.0, 1: 1.5, 2: 1.5, 3: 2.0, 8: 1.0}
    velocity = {}
    for note, gain in zip(notes, gains):
        if note["ch"] == 1 and note["n"] == 74:
            gain = gain * 10 ** (-3 / 20)
        if note["ch"] == LOW:
            gain = gain * 0.45  # one fixed scale for the whole low part, so its loudest notes stay under 127
        velocity[(note["ch"], note["tick"], note["n"])] = int(np.clip(round(note["v"] * gain ** (1 / power[note["ch"]])), 1, 127))
    out = mido.MidiFile(type=mid.type, ticks_per_beat=mid.ticks_per_beat)
    for track in mid.tracks:
        new, tick = mido.MidiTrack(), 0
        for msg in track:
            tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0 and (msg.channel, tick, msg.note) in velocity:
                msg = msg.copy(velocity=velocity[(msg.channel, tick, msg.note)])
            if msg.type == "track_name" and msg.name.startswith("Melody 2"):
                msg = msg.copy(name="Melody 2 (Pan Flute, two voices about 3.5 Hz apart)")
            new.append(msg)
        out.tracks.append(new)
    return out, velocity


def settings(fit35, mid35, mid36, moved):
    """v3.5's fit with its loudness list re-ordered for the new MIDI and the slide notes' levels added."""
    old, new = read_notes(mid35), read_notes(mid36)
    if len(fit35["gains"]) != len(old) or len(old) != len(new):
        raise ValueError("loudness list and note lists differ in length")
    key35 = {(n["ch"], n["tick"], n["n"]): g for n, g in zip(old, fit35["gains"])}
    back = {v: k for k, v in moved.items()}
    gains = []
    for n in new:
        key = (n["ch"], n["tick"], n["n"])
        gains.append(LEVELS[n["n"]] if key in back else key35[key])
    return dict(
        P=copy.deepcopy(fit35["P"]), gains=gains,
        low_slide=dict(
            notes="channel 9 (index 8): every low E, and low G at a bar start",
            table=TABLE, slides={str(k): v for k, v in SLIDES.items()},
            levels={str(k): v for k, v in LEVELS.items()},
            reverb_send=0.0),
        mix_gain_db=MIX_GAIN_DB,
        built_from=dict(fit="handover/settings/v35.json", midi="handover/midi/t1_notes13.mid", tool="tools/t1_v36.py build"))


def build(_args):
    mid35 = mido.MidiFile(V35_MID)
    fit35 = json.load(open(V35_FIT))
    mid36, moved = one_low_part(mid35)
    fit36 = settings(fit35, mid35, mid36, moved)
    for path in (V36_FIT, V36_MID, V36_DELIVERED):
        path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(fit36, open(V36_FIT, "w"), indent=1)
    mid36.save(V36_MID)
    delivered, _ = with_velocities(mid36, fit36["gains"])
    delivered.save(V36_DELIVERED)
    print(f"moved {len(moved)} notes onto the low part; wrote {V36_FIT.name}, {V36_MID.name}, {V36_DELIVERED.name}")


# ---- render

def load_sl(folder):
    sys.path.insert(0, str(folder))
    import sl
    return sl


def slide_line(notes, gains, P, n_samples):
    """The slide notes alone, mono."""
    table, out = P["key_tab"][TABLE], np.zeros(n_samples)
    for note, gain in zip(notes, gains):
        if not is_slide_note(note["ch"], note["n"], note["tick"]):
            continue
        x = slide_note(note["n"], note["d"], table, P["key_rel_short"]) * P.get("key_gain", 1.0) * (note["v"] / 100) * gain
        end = min(n_samples, note["s"] + len(x))
        out[note["s"]:end] += x[:end - note["s"]]
    return out


def render_stems(sl, notes, fit, drums):
    """Every stem of the mix before the mix gain, as (frames, 2) arrays, plus the low part alone."""
    P = copy.deepcopy(sl.DEF)
    P.update(fit["P"])
    n = BARS * BAR + SR
    slides = [is_slide_note(x["ch"], x["n"], x["tick"]) for x in notes]
    rest = [x for x, s in zip(notes, slides) if not s]
    rest_gains = [g for g, s in zip(fit["gains"], slides) if not s]
    st = sl.mix_notes(rest, P, rest_gains, N=n, only=(1, 2, 3, 8))
    line = slide_line(notes, fit["gains"], P, n)
    D = np.zeros((n, 2))
    D[:min(n, len(drums))] = drums[:n]
    # v3.5's sends. The slide notes stay dry, as the FM1 bass was.
    low_echo = sl.reverb(st[8] * 0.08, rt=1.3, lp=5000)
    echo = sl.reverb(st[1] * 0.12 + st[2] * 0.12 + st[3] * 0.10 + st[8] * 0.08, rt=1.3, lp=5000)
    low = st[8] + np.stack([line, line], 1)
    stems = dict(drums=D, melody1=st[1], melody2=st[2], strings=st[3], keys=low, reverb=echo)
    return stems, low + low_echo


def finish(mix, gain_db):
    """Trim, fade the tail, apply the mix gain and v3.5's soft limiter. Returns the mix and its peak before the limiter."""
    mix = mix[:BARS * BAR + int(0.6 * SR)] * 10 ** (gain_db / 20)
    fade = int(0.5 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    peak = float(np.abs(mix).max())
    if peak > 0.999:
        th = 0.85
        a = np.abs(mix)
        m = a > th
        mix[m] = np.sign(mix[m]) * (th + (0.999 - th) * np.tanh((a[m] - th) / (0.999 - th)))
    return mix, peak


def render(args):
    import soundfile as sf
    sl = load_sl(args.sl)
    fit = json.load(open(args.fit))
    notes = sl.read_notes(args.mid)
    if len(notes) != len(fit["gains"]):
        raise SystemExit(f"fit has {len(fit['gains'])} loudness values, MIDI has {len(notes)} notes")
    drums, _ = sf.read(args.drums)
    stems, low_alone = render_stems(sl, notes, fit, drums)
    gain_db = fit.get("mix_gain_db", 0.0) if args.gain_db is None else args.gain_db
    mix, peak = finish(sum(stems.values()), gain_db)
    limited = peak > 0.999
    print(f"slide notes {sum(is_slide_note(x['ch'], x['n'], x['tick']) for x in notes)}, mix gain {gain_db:+.2f} dB, "
          f"peak {peak:.3f}, soft limiter {'ACTED' if limited else 'did not act'}")
    sf.write(args.out, mix, SR, subtype="PCM_16")
    if args.stems:
        g = 10 ** (gain_db / 20)
        for name, x in stems.items():
            sf.write(args.out.replace(".wav", f"_{name}.wav"), x[:BARS * BAR] * g, SR, subtype="PCM_16")
        sf.write(args.out.replace(".wav", "_low_alone.wav"), low_alone[:BARS * BAR + int(0.6 * SR)] * g, SR, subtype="PCM_16")
    return 1 if limited and args.gain_db is None else 0


# ---- level fit

def fit(args):
    """One level per pitch from overtones 1 and 2 after the slide has settled, the original net of drum-only bars."""
    import soundfile as sf
    sl = load_sl(args.sl)
    P = copy.deepcopy(sl.DEF)
    P.update(json.load(open(args.fit))["P"])
    notes = sl.read_notes(args.mid)
    o = sf.read(args.original)[0].mean(1)
    line = slide_line(notes, [1.0] * len(notes), P, BARS * BAR + SR)
    k = np.arange(-int(4 * 0.018 * SR), int(4 * 0.018 * SR) + 1)
    g = np.exp(-0.5 * (k / (0.018 * SR)) ** 2)
    g /= g.sum()
    half = len(g) // 2
    t = (np.arange(len(g)) - half) / SR

    def power(x, f, bars, beat):
        at = [int((b - 1) * BAR + beat * BAR / 4) for b in bars]
        return np.mean([abs(np.sum(x[s - half:s + half + 1] * np.exp(-2j * np.pi * f * t) * g)) ** 2 for s in at])
    plan = {40: ((5, 6, 7, 8, 9, 10, 11, 12), (2, 3, 4), 82.41, (0.38, 0.46, 0.54, 0.62, 0.70)),
            43: ((14, 16, 18, 20), (22, 24, 26), 98.0, (0.42, 0.50, 0.58, 0.66, 0.74))}
    for pitch, (bars, drum_bars, f0, beats) in plan.items():
        d = [10 * np.log10((power(o, h * f0, bars, b) - power(o, h * f0, drum_bars, b)) / power(line, h * f0, bars, b))
             for h in (1, 2) for b in beats]
        level = 10 ** (np.mean(d) / 20)
        print(f"pitch {pitch}: level {level:.4f} (in the tool: {LEVELS[pitch]}), "
              f"{20 * np.log10(level * P.get('key_gain', 1.0)):+.2f} dB against a full-level table, "
              f"spread per point {np.round(np.array(d) - np.mean(d), 1).tolist()}")


# ---- review export

GM = {35: "Low thump (bass drum)", 36: "Kick", 41: "Low floor tom", 42: "Closed hi-hat", 44: "Pedal hi-hat",
      60: "High bongo", 61: "Low bongo", 62: "Muted high conga", 63: "Open high conga / timbale",
      64: "Low conga", 70: "Maracas"}
DRUM_CHANNELS = {4: "Low hand drum", 5: "Swooping drum", 6: "Ringing drum (C)", 7: "High conga (F#)", 9: "Percussion kit"}
PARTS = [("keys", "Low part: one keyboard voice (bar-start slides, bass run, long notes)", LOW),
         ("melody1", "Melody 1: mallet", 1), ("melody2", "Melody 2: pan flute", 2), ("strings", "Strings", 3)]
SENDS = {"melody1": 0.12, "melody2": 0.12, "strings": 0.10}


def review(args):
    """Stems as mp3 (each tonal stem with its own share of the echo) and the note list the review page builds from."""
    import soundfile as sf
    sl = load_sl(args.sl)
    out = Path(args.export)
    out.mkdir(parents=True, exist_ok=True)
    n = BARS * BAR
    gain = 10 ** (json.load(open(args.fit)).get("mix_gain_db", 0.0) / 20)

    def mp3(x, name):
        wav = str(out / "_tmp.wav")
        sf.write(wav, x, SR, subtype="PCM_16")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-codec:a", "libmp3lame", "-q:a", "4", str(out / name)], check=True)
        Path(wav).unlink()
    stem = lambda name: sf.read(args.mix.replace(".wav", f"_{name}.wav"))[0]
    mp3(stem("drums")[:n], "t1_drums.mp3")
    mp3(stem("low_alone")[:n], "t1_keys.mp3")
    for key, send in SENDS.items():
        x = stem(key)[:n]
        mp3(x + sl.reverb(np.vstack([x, np.zeros((SR, 2))]) * send)[:n], f"t1_{key}.mp3")
    mp3(sf.read(args.original)[0][:n], "t1_original.mp3")
    mp3(sf.read(args.mix)[0][:n], "t1_full_mix.mp3")

    mid = mido.MidiFile(args.mid)
    notes = read_notes(mid)
    _, velocity = with_velocities(mid, json.load(open(args.fit))["gains"])
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    spt = BAR / (4 * mid.ticks_per_beat)
    drum_notes = []
    for track in mid.tracks:
        for tick, m in absolute(track):
            if m.type == "note_on" and m.velocity > 0 and m.channel in DRUM_CHANNELS:
                drum_notes.append(dict(
                    start=round(tick * spt / SR, 4), length=0.1, pitch=m.note,
                    drum=GM.get(m.note, "Percussion %d" % m.note) if m.channel == 9 else DRUM_CHANNELS[m.channel],
                    channel=m.channel + 1, loudness=m.velocity, bar=int(tick * spt // BAR) + 1,
                    beat=round((tick * spt % BAR) / (BAR / 4) + 1, 3)))
    doc = dict(
        track="sabgm_t1", version=args.label, sample_rate=SR, length_seconds=round(n / SR, 3), bpm=100.03, beats_per_bar=4,
        bar_starts_seconds=[round(i * BAR / SR, 4) for i in range(BARS + 1)], original="t1_original.mp3", full_mix="t1_full_mix.mp3",
        parts=[dict(id="drums", name="Drums and percussion (cut from the original)", audio="t1_drums.mp3", approximate=True,
                    notes=sorted(drum_notes, key=lambda d: d["start"]))],
        notes_on_files="All audio files start at time zero and have the same length. Each tonal stem includes its own share "
                       "of the echo. The stems add up to the full mix. Drums are slices of the original recording, so their "
                       "note list is only an approximate guide. The low part's bar-start notes slide up into pitch; the note "
                       "list shows the pitch they arrive at.")
    for key, name, channel in PARTS:
        doc["parts"].append(dict(id=key, name=name, audio=f"t1_{key}.mp3", notes=[
            dict(start=round(x["s"] / SR, 4), length=round(x["d"], 4), pitch=x["n"],
                 note=f"{names[x['n'] % 12]}{x['n'] // 12 - 1}", loudness=velocity[(x["ch"], x["tick"], x["n"])],
                 bar=int(x["s"] // BAR) + 1, beat=round((x["s"] % BAR) / (BAR / 4) + 1, 3))
            for x in notes if x["ch"] == channel]))
    json.dump(doc, open(out / "t1_notes.json", "w"), indent=1)
    print("review export:", [(p["id"], len(p["notes"])) for p in doc["parts"]], f"(mix gain {20 * np.log10(gain):+.2f} dB is in the stems)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("build").set_defaults(run=build)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--mid", default=str(V36_MID))
    common.add_argument("--fit", default=str(V36_FIT))
    common.add_argument("--sl", default=str(HERE / "handover/scripts"), help="folder holding sl.py")
    p = sub.add_parser("fit", parents=[common])
    p.add_argument("original")
    p.set_defaults(run=fit)
    p = sub.add_parser("render", parents=[common])
    p.add_argument("drums"), p.add_argument("out")
    p.add_argument("--stems", action="store_true")
    p.add_argument("--gain-db", type=float, default=None, help="override the fit's mix gain (0 shows the unlimited peak)")
    p.set_defaults(run=render)
    p = sub.add_parser("review", parents=[common])
    p.add_argument("mix"), p.add_argument("original"), p.add_argument("export")
    p.add_argument("--label", default="v3.6")
    p.set_defaults(run=review)
    args = ap.parse_args(argv)
    return args.run(args) or 0


if __name__ == "__main__":
    sys.exit(main())
