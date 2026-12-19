"""Play MIDI written by a symbolic music model (see docs/research/symbolic-music-model.md)."""
from pathlib import Path

# Same FM1 effect setup as the StoneAge town scene.
FX = [(0, 1), (1, 0), (2, 112), (4, 1), (5, 2), (6, 19), (7, 14), (8, 0)]
POLYPHONY = 3  # simultaneous FM1 notes the engine allows


def _varint(data, i):
    value = 0
    while True:
        byte = data[i]
        i += 1
        value = value << 7 | byte & 0x7F
        if not byte & 0x80:
            return value, i


def read_notes(data):
    """Parse a standard MIDI file into sorted (start_ms, end_ms, pitch, velocity), drums skipped."""
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    ntrks, division = int.from_bytes(data[10:12], "big"), int.from_bytes(data[12:14], "big")
    if division & 0x8000:
        raise ValueError("SMPTE time is not supported")
    tracks, i = [], 14
    for _ in range(ntrks):
        size = int.from_bytes(data[i + 4:i + 8], "big")
        tracks.append(data[i + 8:i + 8 + size])
        i += 8 + size
    raw, tempos = [], [(0, 500000)]
    for track in tracks:
        i, tick, status = 0, 0, 0
        while i < len(track):
            delta, i = _varint(track, i)
            tick += delta
            if track[i] & 0x80:
                status = track[i]
                i += 1
            if status == 0xFF:
                kind = track[i]
                size, i = _varint(track, i + 1)
                if kind == 0x51:
                    tempos.append((tick, int.from_bytes(track[i:i + 3], "big")))
                i += size
            elif status in (0xF0, 0xF7):
                size, i = _varint(track, i)
                i += size
            elif status >> 4 in (0xC, 0xD):
                i += 1
            else:
                if status >> 4 in (0x8, 0x9) and status & 15 != 9:
                    on = status >> 4 == 9 and track[i + 1] > 0
                    raw.append((tick, status & 15, track[i], track[i + 1] if on else 0))
                i += 2
    tempos.sort()

    def ms(tick):
        total, last_tick, tempo = 0.0, 0, 500000
        for t, new in tempos:
            if t >= tick:
                break
            total += (t - last_tick) * tempo / division / 1000
            last_tick, tempo = t, new
        return total + (tick - last_tick) * tempo / division / 1000

    notes, held = [], {}
    for tick, channel, pitch, velocity in sorted(raw, key=lambda e: (e[0], e[3] > 0)):
        key = channel, pitch
        if velocity:
            held.setdefault(key, []).append((tick, velocity))
        elif held.get(key):
            start, level = held[key].pop(0)
            notes.append((round(ms(start)), max(round(ms(tick)), round(ms(start)) + 30), pitch, level))
    return sorted(notes)


def fit(notes, polyphony=POLYPHONY):
    """Drop the quietest-lowest newcomers beyond the polyphony limit; trim same-pitch overlaps."""
    kept, active = [], []  # active: end times
    last_end = {}
    for start, end, pitch, velocity in notes:
        active = [e for e in active if e > start]
        if len(active) >= polyphony:
            continue
        start = max(start, last_end.get(pitch, 0))
        if end <= start:
            continue
        kept.append((start, end, pitch, velocity))
        active.append(end)
        last_end[pitch] = end
    return kept


def score(end, rng, path, split=False):
    """Loop the model's MIDI to fill `end` ms. With split, bass (below pitch 50) and lead take channels 1 and 2."""
    notes = read_notes(Path(path).read_bytes())
    if not notes:
        raise ValueError(f"{path} has no notes")
    notes = fit(notes)
    length = max(e for _, e, _, _ in notes) + 500
    events = [(0, (0xC0, 0))]
    events.extend((0, (0xB1, cc, value)) for cc, value in FX)
    offset = 0
    while 500 + offset < end:
        for start, stop, pitch, velocity in notes:
            t = 500 + offset + start
            if t >= end:
                break
            channel = (1 if pitch < 50 else 2) if split else 0
            events.append((t, (0x90 | channel, pitch, max(1, min(127, velocity)))))
            events.append((min(end, 500 + offset + stop), (0x80 | channel, pitch, 0)))
        offset += length
    return sorted(events, key=lambda event: event[0])
