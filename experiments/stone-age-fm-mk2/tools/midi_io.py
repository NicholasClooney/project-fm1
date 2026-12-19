"""Minimal standard MIDI file reader: notes in seconds, per track. Stdlib only."""
from pathlib import Path


def _chunks(b):
    ppq = int.from_bytes(b[12:14], "big")
    i, out = 14, []
    while i < len(b):
        n = int.from_bytes(b[i + 4:i + 8], "big")
        out.append(b[i + 8:i + 8 + n])
        i += 8 + n
    return ppq, out


def _events(track):
    """Yield (tick, status, data1, data2) for channel events, ('tempo', us) for set-tempo."""
    p, tick, last = 0, 0, None
    while p < len(track):
        d = 0
        while True:
            v = track[p]; p += 1
            d = d * 128 + (v & 127)
            if v < 128:
                break
        tick += d
        m = track[p]; p += 1
        if m == 255:
            meta = track[p]; p += 1
            n = 0
            while True:
                v = track[p]; p += 1
                n = n * 128 + (v & 127)
                if v < 128:
                    break
            data = track[p:p + n]; p += n
            if meta == 81:
                yield tick, "tempo", int.from_bytes(data, "big"), 0
            elif meta == 47:
                return
            continue
        if m in (240, 247):
            n = 0
            while True:
                v = track[p]; p += 1
                n = n * 128 + (v & 127)
                if v < 128:
                    break
            p += n
            continue
        if m < 128:
            d1, m = m, last
        else:
            d1 = track[p]; p += 1
            last = m
        if m >> 4 in (12, 13):
            yield tick, m, d1, 0
            continue
        d2 = track[p]; p += 1
        yield tick, m, d1, d2


def read_notes(path, tempo_us=500000):
    """Return {track_index: [dict(start_s, dur_s, midi, vel)]} sorted by start. Tempo map from all tracks."""
    ppq, chunks = _chunks(Path(path).read_bytes())
    tempos = []
    for c in chunks:
        tempos += [(t, a) for t, s, a, _ in _events(c) if s == "tempo"]
    if not any(t == 0 for t, _ in tempos):
        tempos.append((0, tempo_us))
    tempos = sorted(set(tempos))

    def secs(tick):
        s, prev_t, cur = 0.0, 0, tempos[0][1]
        for t, us in tempos[1:]:
            if t >= tick:
                break
            s += (t - prev_t) * cur / 1e6 / ppq
            prev_t, cur = t, us
        return s + (tick - prev_t) * cur / 1e6 / ppq

    out = {}
    for ti, c in enumerate(chunks):
        held, notes = {}, []
        for tick, s, k, v in _events(c):
            if s == "tempo":
                continue
            on = s >> 4 == 9 and v
            off = s >> 4 == 8 or (s >> 4 == 9 and not v)
            if on:
                held[(s & 15, k)] = (tick, v)
            elif off and (s & 15, k) in held:
                t0, v0 = held.pop((s & 15, k))
                notes.append(dict(start_s=secs(t0), dur_s=secs(tick) - secs(t0), midi=k, vel=v0))
        if notes:
            out[ti] = sorted(notes, key=lambda n: (n["start_s"], n["midi"]))
    return out
