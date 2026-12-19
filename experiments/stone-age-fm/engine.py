"""Play generative music on the FM1."""
import argparse
from datetime import datetime, timezone
import importlib
import json
import math
from pathlib import Path
import random
import signal
import time

import rtmidi

import eve
import modelmusic
import organ
import stoneage
import voices

from fm1 import pick, seconds

EMULATOR = "emu"  # M18 part A renderer
GAP = 35  # milliseconds
FX = [(0, 1), (1, 0), (2, 32), (4, 1), (5, 2), (6, 100), (7, 96),
      (8, 1), (9, 72), (10, 50), (11, 45)]
RESET = [(0xB0, 123, 0), (0xC0, 1), (0xC0, 0),
         (0xB1, 0, 0), (0xB1, 4, 0), (0xB1, 8, 0)]


def score(end, rng):
    events = [(0, (0xC0, 0))]
    events.extend((0, (0xB1, cc, value)) for cc, value in FX)
    # Alternate D octaves so the next drone can enter before the last fades.
    notes = []
    t, root = 500, 38
    while t < end:
        notes.append((t, root, rng.randint(44, 49), rng.randint(10000, 12000)))
        t += rng.randint(8000, 9500)
        root = 88 - root  # D2 / D3

    # Let suspended fourths and ninths drift into minor thirds and sevenths.
    t, previous = 500, None
    while t < end:
        chord = [(57, 64, 67), (57, 60, 65), (55, 60, 64), (53, 57, 62)][t // 24000 % 4]
        pitch = rng.choice([p for p in chord if p != previous])
        notes.append((t, pitch, rng.randint(39, 44), rng.randint(8000, 9200)))
        previous = pitch
        t += rng.randint(4800, 5700)

    t = rng.randint(12000, 21000)
    while t < end:
        notes.append((t, rng.choice([74, 76, 81, 84]), rng.randint(35, 39), rng.randint(4000, 6000)))
        t += rng.randint(15000, 29000)

    # Each sustained layer overlaps at most two notes. Release the optional
    # high voice first if a fourth sustained note needs its slot.
    active = {}
    cutoff = 32
    for t, pitch, velocity, duration in sorted(notes):
        if pitch >= 74 and end - t < 4000:
            continue
        for key, off in list(active.items()):
            if off <= t:
                events.append((active.pop(key), (0x80, key, 0)))
        if len(active) == 4:
            if pitch >= 74:
                continue
            high = max(active)
            del active[high]
            events.append((t, (0x80, high, 0)))
        cutoff = max(26, min(46, cutoff + rng.choice([-2, -1, 1, 2])))
        events.append((t, (0xB1, 2, cutoff)))
        events.append((t, (0x90, pitch, velocity)))
        active[pitch] = min(end, t + duration)
    events.extend((off, (0x80, pitch, 0)) for pitch, off in active.items())

    for t in range(1000, end, 500):
        mix = round(45 + 30 * math.sin(math.tau * t / 47000))
        events.append((t, (0xB1, 11, mix)))
    return sorted(events, key=lambda event: event[0])


def play(events, end, port=None, logfile=None, *, setup=()):
    start = time.monotonic()
    last = -GAP
    active = set()

    def elapsed():
        return (time.monotonic() - start) * 1000

    def send(t, message):
        nonlocal last
        t = max(t, last + GAP)
        raw = bytes(message).hex(" ").upper()
        if port is None:
            print(f"{t / 1000:8.3f}s  {raw}")
            last = t
            return
        time.sleep(max(0, t - elapsed()) / 1000)
        try:
            port.send_message(list(message))
        finally:
            last = elapsed()
        event = dict(monotonic=time.monotonic(), wall=datetime.now(timezone.utc).isoformat(),
                     direction="TX", hex=raw)
        print(json.dumps(event), file=logfile, flush=True)

    try:
        for t, message in setup:
            send(t, message)
        # Anchor music to the actual last write, even if BLE ran late.
        offset = last + 1000 if setup else 0
        end += offset
        for t, message in events:
            if message[0] == 0x90:
                active.add(message[1])
            send(t + offset, message)
            if message[0] == 0x80:
                active.discard(message[1])
        if port is not None:
            time.sleep(max(0, end - elapsed()) / 1000)
    except KeyboardInterrupt:
        end = elapsed()
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        for pitch in sorted(active):
            send(end, (0x80, pitch, 0))
        for message in RESET:
            send(end, message)


# Voice file per MIDI channel (0-based) for each style, used by the mac backend.
CHANNEL_VOICES = {
    "space": {0: "deep-organ"},
    "eve": {0: None},  # the seeded organ variant, as on the FM1
    "stoneage": {0: "bass", 1: "lead", 2: "pad"},
    "model": {0: "bass", 1: "lead"},  # split by pitch, below 50 is bass
}


def eve_variant(seed):
    """Organ variant for an EVE run. Leaves the engine's own rng untouched."""
    return random.Random(seed).randrange(len(organ.VARIANTS))


def parts(events, style, load=voices.load, variant=0, voice=None):
    """Group note events (ms, MIDI message) into emulator parts, one per channel.

    voice, when given, is 155 bytes used for every channel.
    """
    by_channel = {}
    for t, message in events:
        kind, channel = message[0] & 0xF0, message[0] & 0x0F
        if kind not in (0x80, 0x90):
            continue
        on = kind == 0x90 and message[2] > 0
        by_channel.setdefault(channel, []).append(
            (t / 1000, "on" if on else "off", message[1], message[2] if on else 0))
    voice_names = CHANNEL_VOICES[style]

    def voice_for(channel):
        if voice is not None:
            return voice
        name = voice_names.get(channel, voice_names[0])
        return load(voices.ORGAN_FILES[variant] if name is None else name)

    return [dict(voice=voice_for(channel), channel=channel, events=notes)
            for channel, notes in sorted(by_channel.items())]


def mac_render(events, end, style, emu, wav=None, load=voices.load, variant=0, voice=None):
    """Render offline, then write a WAV or play it. Returns the audio."""
    audio = emu.render(parts(events, style, load, variant, voice), end / 1000 + 2)
    if wav:
        emu.write_wav(audio, wav)
    else:
        emu.play(audio, 44100)
    return audio


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", choices=("space", "stoneage", "eve", "model"), default="space")
    parser.add_argument("--scene", choices=stoneage.SCENES)
    parser.add_argument("--secs", type=seconds, default=120)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--backend", choices=("fm1", "mac"), default="fm1",
                        help="fm1 plays over BLE, mac renders on the Mac emulator")
    parser.add_argument("--wav", help="with --backend mac, write this WAV instead of playing")
    parser.add_argument("--voice-file", help="155-byte .vced voice: sent to the FM1 RAM, or used for every mac part")
    parser.add_argument("--midi", type=Path, help="MIDI file from a symbolic music model, for --style model")
    parser.add_argument("--eve-program", help="override the temporary organ with preset 0–127 or current RAM")
    args = parser.parse_args()
    end = round(args.secs * 1000)
    rng = random.Random(args.seed)
    if args.wav and args.backend != "mac":
        parser.error("--wav requires --backend mac")
    if args.scene and args.style != "stoneage":
        parser.error("--scene requires --style stoneage")
    if args.eve_program is not None and args.style != "eve":
        parser.error("--eve-program requires --style eve")
    voice = Path(args.voice_file).read_bytes() if args.voice_file else None
    if voice is not None and (len(voice) != 155 or max(voice) > 127):
        parser.error("--voice-file expects 155 seven-bit VCED bytes")
    if voice is not None and args.eve_program is not None:
        parser.error("--voice-file replaces the organ; drop --eve-program")
    setup = organ.load_vced(GAP, voice) if voice is not None and args.backend == "fm1" else ()
    variant = eve_variant(args.seed)
    if args.midi and args.style != "model":
        parser.error("--midi requires --style model")
    if args.style == "model" and not args.midi:
        parser.error("--style model requires --midi")
    if args.style == "model":
        events = modelmusic.score(end, rng, args.midi, split=args.backend == "mac")
    elif args.style == "stoneage":
        events = stoneage.score(end, rng, args.scene or "town", split=args.backend == "mac")
    elif args.style == "eve":
        value = args.eve_program
        program = None
        if value is None:
            if voice is None:
                setup = organ.load(GAP, variant)
        elif value != "current":
            if value not in map(str, range(128)):
                parser.error("--eve-program expects 0–127 or current")
            program = int(value)
        events = eve.score(end, rng, FX, program)
    else:
        events = score(end, rng)
    if args.backend == "mac":
        emu = importlib.import_module(EMULATOR)
        mac_render(events, end, args.style, emu, args.wav, variant=variant, voice=voice)
        return
    if args.dry_run:
        play(events, end, setup=setup)
        return

    port = rtmidi.MidiOut()
    index = pick(port.get_ports(), "FM-1_BLE")
    Path("logs").mkdir(exist_ok=True)
    with Path("logs/midi.jsonl").open("a", encoding="utf-8") as logfile:
        port.open_port(index)
        try:
            play(events, end, port, logfile, setup=setup)
        finally:
            port.close_port()


if __name__ == "__main__":
    main()
