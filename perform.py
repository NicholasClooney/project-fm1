"""Perform composed multi-channel MIDI: one FM voice per layer, rendered headlessly to WAV.

    python perform.py song.mid out.wav [--voice 0=lead --voice 1=bass] [--tail 2]
    python perform.py song.mid --hardware      # lead layer only, on the FM1 over BLE MIDI

Wraps the M18 emulator (emu.py, voices.py) without editing it. Each channel is one
layer and gets one 155-byte VCED voice from voices/. Layers are named by --voice,
then by the track name (bass, lead, pad, accompaniment, organ), then by register: the lowest layer
is bass, the highest is lead, the rest are pad. Channel 10 (drums) is skipped.
"""
import argparse
from pathlib import Path

LAYERS = {"bass": "bass", "lead": "lead", "pad": "pad", "accompaniment": "pad", "organ": "deep-organ"}
DRUMS = 9


def read_vlq(data, i):
    value = 0
    while True:
        byte = data[i]
        i += 1
        value = value << 7 | byte & 0x7F
        if not byte & 0x80:
            return value, i


def parse(data):
    """Standard MIDI file bytes -> (events, names).

    events: [(ms, (status, d1, d2))] note on/off only, sorted, tempo map applied.
    names: {channel: track name} from track name meta events (first channel in the track).
    """
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    ntracks, division = int.from_bytes(data[10:12], "big"), int.from_bytes(data[12:14], "big")
    if division & 0x8000:
        raise ValueError("SMPTE time division is not supported")
    i = 14
    raw, tempos, names = [], [(0, 500000)], {}
    for _ in range(ntracks):
        if data[i:i + 4] != b"MTrk":
            raise ValueError("missing track chunk")
        end = i + 8 + int.from_bytes(data[i + 4:i + 8], "big")
        i += 8
        tick, status, title, seen = 0, 0, None, False
        while i < end:
            delta, i = read_vlq(data, i)
            tick += delta
            if data[i] == 0xFF:
                kind = data[i + 1]
                length, j = read_vlq(data, i + 2)
                body = data[j:j + length]
                i = j + length
                if kind == 3 and title is None:
                    title = body.decode("latin-1").strip().lower()
                elif kind == 0x51 and length == 3:
                    tempos.append((tick, int.from_bytes(body, "big")))
                continue
            if data[i] in (0xF0, 0xF7):
                length, i = read_vlq(data, i + 1)
                i += length
                continue
            if data[i] & 0x80:
                status = data[i]
                i += 1
            size = 1 if status & 0xF0 in (0xC0, 0xD0) else 2
            args = data[i:i + size]
            i += size
            if status & 0xF0 in (0x80, 0x90):
                raw.append((tick, (status, args[0], args[1])))
                if title and not seen:
                    names[status & 0x0F] = title
                    seen = True
    tempos.sort()
    events = []
    for tick, message in sorted(raw, key=lambda e: e[0]):
        events.append((ticks_to_ms(tick, tempos, division), message))
    return events, names


def ticks_to_ms(tick, tempos, division):
    ms, last_tick, tempo = 0.0, 0, tempos[0][1]
    for t, value in tempos[1:]:
        if t >= tick:
            break
        ms += (t - last_tick) * tempo / division / 1000
        last_tick, tempo = t, value
    return ms + (tick - last_tick) * tempo / division / 1000


def assign(events, names, overrides=()):
    """Pick a voice name per channel (see module docstring)."""
    pitches = {}
    for _, (status, note, velocity) in events:
        channel = status & 0x0F
        if status & 0xF0 == 0x90 and velocity and channel != DRUMS:
            pitches.setdefault(channel, []).append(note)
    chosen = dict(overrides)
    for channel, title in names.items():
        for word, voice in LAYERS.items():
            if channel in pitches and channel not in chosen and word in title:
                chosen[channel] = voice
    mean = {c: sum(p) / len(p) for c, p in pitches.items()}
    free = sorted((c for c in mean if c not in chosen), key=mean.get)
    for rank, channel in enumerate(free):
        chosen[channel] = "bass" if rank == 0 and len(mean) > 1 else \
            "lead" if rank == len(free) - 1 and len(mean) > 1 else "pad"
    return {c: chosen[c] for c in sorted(mean)}


def parts(events, voice_names, load):
    by_channel = {}
    for ms, (status, note, velocity) in events:
        channel = status & 0x0F
        if channel not in voice_names:
            continue
        on = status & 0xF0 == 0x90 and velocity > 0
        by_channel.setdefault(channel, []).append((ms / 1000, "on" if on else "off", note, velocity if on else 0))
    return [dict(voice=load(voice_names[c]), channel=c, events=notes)
            for c, notes in sorted(by_channel.items())]


def perform(events, voice_names, emu, load, tail=2.0):
    """Render events to float32 (n, 2), normalised only if the mix would clip."""
    end = max((ms for ms, _ in events), default=0) / 1000 + tail
    audio = emu.render(parts(events, voice_names, load), end)
    peak = float(abs(audio).max()) if audio.size else 0.0
    return audio / peak * 0.95 if peak > 1 else audio


def lead_only(events, voice_names):
    """Events of the lead layer, moved to channel 0, for the single voice FM1 path."""
    lead = [c for c, v in voice_names.items() if v == "lead"]
    channel = lead[0] if lead else min(voice_names)
    return [(ms, (m[0] & 0xF0, m[1], m[2])) for ms, m in events if m[0] & 0x0F == channel]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("midi")
    ap.add_argument("wav", nargs="?")
    ap.add_argument("--voice", action="append", default=[], metavar="CH=NAME",
                    help="override: 0-based channel = voice file in voices/")
    ap.add_argument("--tail", type=float, default=2.0, help="seconds after the last event")
    ap.add_argument("--hardware", action="store_true", help="play the lead layer on the FM1")
    args = ap.parse_args(argv)
    events, names = parse(Path(args.midi).read_bytes())
    overrides = {int(k): v for k, v in (s.split("=") for s in args.voice)}
    voice_names = assign(events, names, overrides)
    print("layers:", ", ".join(f"ch{c + 1}={v}" for c, v in voice_names.items()))
    if args.hardware:
        import rtmidi

        import engine
        from fm1 import pick
        lead = lead_only(events, voice_names)
        end = lead[-1][0] + 500 if lead else 0
        port = rtmidi.MidiOut()
        port.open_port(pick(port.get_ports(), "FM-1_BLE"))
        try:
            with Path("logs/midi.jsonl").open("a", encoding="utf-8") as logfile:
                engine.play(lead, end, port, logfile)
        finally:
            port.close_port()
        return
    if not args.wav:
        ap.error("wav path required")
    import emu
    import voices
    audio = perform(events, voice_names, emu, voices.load, args.tail)
    emu.write_wav(audio, args.wav)
    print(f"wrote {args.wav}: {len(audio) / 44100:.1f}s")


if __name__ == "__main__":
    main()
