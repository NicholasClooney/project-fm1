"""Perform composed multi-channel MIDI: one FM voice per layer, rendered headlessly to WAV.

    python perform.py song.mid out.wav [--voice 0=lead --voice 1=bass] [--tail 2]
    python perform.py song.mid --hardware      # lead layer only, on the FM1 over BLE MIDI

Wraps the M18 emulator (lib/fm1-core emu.py, voices.py) without editing it. Each channel is one
layer and gets one 155-byte VCED voice from voices/. Layers are named by --voice,
then by the track name (bass, lead, pad, accompaniment, organ), then by register: the lowest layer
is bass, the highest is lead, the rest are pad. Channel 10 (drums) is skipped.
"""
import argparse
from pathlib import Path

LAYERS = {"bass": "bass", "lead": "lead", "pad": "pad", "accompaniment": "pad", "organ": "deep-organ"}
DRUMS = 9
ROLES = ("lead", "accompaniment", "bass", "percussion")
# Drum voices are pitched FM, so each GM drum gets its own register: kick low, snare mid, hat high.
DRUM_NOTES = {35: 30, 36: 30, 38: 52, 40: 52, 42: 84, 44: 84, 46: 84}
GRAMMAR = "profiles/stoneage-grammar.json"
SCENES = ("town", "battle", "dungeon")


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


def scene_assign(events, names, scene, exists):
    """Voice per channel from track names: '<scene>-<role>' for each layer with a voice file."""
    used = {status & 0x0F for _, (status, _, velocity) in events if status & 0xF0 == 0x90 and velocity}
    return {c: f"{scene}-{names[c]}" for c in sorted(used)
            if names.get(c) in ROLES and exists(f"{scene}-{names[c]}")}


def scene_midi(scene, seed, grammar_path=GRAMMAR):
    """Compose one piece with the grammar's scene section merged over its top level."""
    import json

    import composer
    grammar = json.loads(Path(grammar_path).read_text())
    merged = {**grammar, **grammar["scenes"][scene], "name": f"{grammar.get('name', 'grammar')}-{scene}"}
    del merged["scenes"]
    piece, _ = composer.generate({**composer.DEFAULT_GRAMMAR, **merged}, seed, [], 20)
    return composer.to_midi(piece), f"{scene} {piece.form} {piece.bars} bars {piece.mode} {piece.bpm} bpm"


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
        if voice_names[channel].endswith("-percussion"):
            note = DRUM_NOTES.get(note, 60)
        by_channel.setdefault(channel, []).append((ms / 1000, "on" if on else "off", note, velocity if on else 0))
    return [dict(voice=load(voice_names[c]), channel=c, events=notes)
            for c, notes in sorted(by_channel.items())]


def perform(events, voice_names, emu, load, tail=2.0, target=None):
    """Render events to float32 (n, 2), normalised only if the mix would clip."""
    end = max((ms for ms, _ in events), default=0) / 1000 + tail
    audio = emu.render(parts(events, voice_names, load), end)
    peak = float(abs(audio).max()) if audio.size else 0.0
    if target and peak:
        return audio / peak * target  # listening level
    return audio / peak * 0.95 if peak > 1 else audio


def lead_only(events, voice_names):
    """Events of the lead layer, moved to channel 0, for the single voice FM1 path."""
    lead = [c for c, v in voice_names.items() if v == "lead"]
    channel = lead[0] if lead else min(voice_names)
    return [(ms, (m[0] & 0xF0, m[1], m[2])) for ms, m in events if m[0] & 0x0F == channel]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="+", help="song.mid out.wav, or just out.wav with --scene")
    ap.add_argument("--scene", choices=sorted(SCENES), help="compose a piece of this scene and use its voice set")
    ap.add_argument("--seed", type=int, default=0, help="composer seed for --scene")
    ap.add_argument("--grammar", default=GRAMMAR, help="grammar for --scene")
    ap.add_argument("--save-midi", metavar="PATH", help="also write the composed MIDI (with --scene)")
    ap.add_argument("--voice", action="append", default=[], metavar="CH=NAME",
                    help="override: 0-based channel = voice file in voices/")
    ap.add_argument("--tail", type=float, default=2.0, help="seconds after the last event")
    ap.add_argument("--hardware", action="store_true", help="play the lead layer on the FM1")
    args = ap.parse_args(argv)
    if args.scene:
        if len(args.paths) != 1:
            ap.error("with --scene give only the wav path")
        data, summary = scene_midi(args.scene, args.seed, args.grammar)
        print("composed", summary)
        if args.save_midi:
            Path(args.save_midi).parent.mkdir(parents=True, exist_ok=True)
            Path(args.save_midi).write_bytes(data)
        args.wav = args.paths[0]
    else:
        if len(args.paths) > 2:
            ap.error("expected song.mid [out.wav]")
        data, args.wav = Path(args.paths[0]).read_bytes(), (args.paths[1] if len(args.paths) > 1 else None)
    events, names = parse(data)
    overrides = {int(k): v for k, v in (s.split("=") for s in args.voice)}
    if args.scene:
        import voices
        voice_names = scene_assign(events, names, args.scene, lambda n: (voices.DIR / f"{n}.vced").exists())
        voice_names.update(overrides)
    else:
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
    audio = perform(events, voice_names, emu, voices.load, args.tail, 0.8 if args.scene else None)
    emu.write_wav(audio, args.wav)
    print(f"wrote {args.wav}: {len(audio) / 44100:.1f}s")


if __name__ == "__main__":
    main()
