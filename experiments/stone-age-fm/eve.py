"""Original half-time music guided by the EVE favourites."""
import json
import math
from pathlib import Path

# Minor pentatonic offsets: bass, sustained pair, low pulses, bright reply.
VOICINGS = (
    (0, (12, 19), (7, 3), 24),
    (3, (15, 19), (10, 7), 22),
    (5, (12, 17), (10, 15), 24),
    (-2, (10, 17), (5, 7), 22),
)


def score(end, rng, fx, program=None):
    profiles = json.loads(Path(__file__).with_name("profiles").joinpath("eve.json").read_text())
    beat = 120000 / profiles["favourites"]["median"]["bpm"]
    depth = profiles["165908222"]["rms_spread_db"]
    tonic = rng.randint(34, 36)
    events = [] if program is None else [(0, (0xC0, program))]
    events.extend((0, (0xB1, cc, value)) for cc, value in fx)

    def note(start, stop, offset, velocity):
        if end - start < 200:
            return
        pitch = tonic + offset
        events.append((start, (0x90, pitch, velocity)))
        events.append((min(end, stop), (0x80, pitch, 0)))

    def swell(slot):
        return round(depth * (1 - math.cos(math.tau * slot / 16)) / 2)

    phrase = 0
    while (start := 500 + round(phrase * 8 * beat)) < end:
        bass, pair, pulses, reply = VOICINGS[phrase % len(VOICINGS)]
        # Build from bass to a full chord, peel off the upper notes first.
        # Each fresh attack carries the swell. No edits to sounding voices.
        def at(slot):
            return start + round(slot * beat / 2)

        note(start, at(16) - 60, bass, 40 + swell(phrase * 4))
        note(at(1), at(15), pair[0], 42 + swell(1))
        note(at(4), at(14), pair[1], 42 + swell(4))
        # Reserve the fourth voice for at most three pulses and one reply.
        for slot in sorted(rng.sample((2, 5, 8, 10, 12), rng.randint(1, 3))):
            note(at(slot), at(slot + 1) - 90, rng.choice(pulses), 36 + swell(slot))
        if rng.random() < .75:
            slot = rng.choice((7, 9, 13))
            note(at(slot), at(slot + 1) - 180, reply, 54 + swell(slot))
        phrase += 1
    return sorted(events, key=lambda event: event[0])
