"""Original half-time music guided by the EVE favourites."""
import json
import math
from pathlib import Path

# Minor pentatonic offsets: bass, sustained pair, low pulses, bright reply.
# Neighbouring pairs keep a common tone or move by a minor third.
VOICINGS = (
    (0, (12, 19), (7, 3), 24),
    (3, (15, 19), (10, 7), 22),
    (5, (15, 17), (12, 10), 24),
    (-2, (10, 17), (5, 7), 22),
)


def score(end, rng, fx, program=0):
    profiles = json.loads(Path(__file__).with_name("profiles").joinpath("eve.json").read_text())
    median = profiles["favourites"]["median"]
    beat = 120000 / median["bpm"]
    # Budget three held notes per two bars. The fourth voice fills half-beats.
    probability = (median["onsets_per_s"] * 8 * beat / 1000 - 3) / 16
    depth = profiles["165908222"]["rms_spread_db"]
    tonic = rng.randint(34, 36)
    events = [] if program is None else [(0, (0xC0, program))]
    events.extend((0, (0xB1, cc, value)) for cc, value in fx)

    def note(start, duration, offset, velocity):
        if end - start < 200:
            return
        pitch = tonic + offset
        events.append((start, (0x90, pitch, velocity)))
        events.append((min(end, round(start + duration)), (0x80, pitch, 0)))

    phrase = 0
    while (start := 500 + round(phrase * 8 * beat)) < end:
        bass, pair, pulses, reply = VOICINGS[phrase % len(VOICINGS)]
        note(start, 8 * beat, bass, 40)
        for i, offset in enumerate(pair):
            delay = 140 + 140 * i
            note(start + delay, 8 * beat - delay - 120, offset, rng.randint(37, 41))

        spark = rng.choice((5, 9, 13))
        for slot in range(16):
            t = start + round(slot * beat / 2)
            # One broad tide over four bars. Move the filter on held notes too.
            wave = (1 - math.cos(math.tau * (phrase * 16 + slot) / 32)) / 2
            if t >= end:
                break
            events.append((t, (0xB1, 2, round(26 + depth * wave))))
            if slot == spark:
                note(t, beat * .3, reply, 46)
            elif rng.random() < probability:
                note(t, beat * .38, pulses[0] if slot % 2 == 0 else rng.choice(pulses),
                     round(32 + depth * wave))
        phrase += 1
    return sorted(events, key=lambda event: event[0])
