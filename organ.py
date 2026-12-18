"""RAM-only FM1 drawbar voice shared by the engine and audition tool."""
from fm1 import validate


def edit(address, value):
    message = bytes((0xF0, 0x43, 0x10, address // 128, address % 128, value, 0xF7))
    validate(message, False)
    return message


# OP6 .. OP1: coarse ratio (0 means 1/2), level, detune.
DRAWBARS = ((0, 74, 7), (1, 80, 7), (1, 69, 8),
            (2, 70, 6), (3, 61, 7), (4, 55, 8))


# Same 155 writes, only operator levels and feedback differ. Unheard, chosen by seed.
VARIANTS = (
    (DRAWBARS, 0),                                                            # deep organ
    (DRAWBARS[:3] + ((2, 58, 6), (3, 40, 7), (4, 28, 8)), 0),                 # darker
    (((0, 66, 7), (1, 80, 7), (1, 69, 8), (2, 64, 6), (3, 78, 7), (4, 48, 8)), 3),  # reedier
)


def organ_edits(variant=0):
    """Send after PC, before FX and notes. All six operators in parallel."""
    drawbars, feedback = VARIANTS[variant]
    for op, (coarse, level, detune) in enumerate(drawbars):
        # Fast rates, sustain at full level until key-up. Zero scaling depths.
        values = (94, 99, 99, 80, 99, 99, 99, 0,
                  50, 0, 0, 0, 0, 0, 0, 2, level, 0, coarse, 0, detune)
        for offset, value in enumerate(values):
            yield edit(21 * op + offset, value)

    globals_ = (
        99, 99, 99, 99, 50, 50, 50, 50,  # flat pitch EG
        31, feedback, 1,                  # algorithm 32, feedback, key sync
        35, 0, 0, 0, 0, 0, 0,             # LFO with no modulation
        24, *b"DEEP ORGAN",
    )
    for address, value in enumerate(globals_, start=126):
        yield edit(address, value)


def load(gap, variant=0):
    """Select program 0 from another program, then replace its RAM voice."""
    events = [(0, (0xC0, 1)), (100, (0xC0, 0))]
    events.extend((200 + i * gap, message) for i, message in enumerate(organ_edits(variant)))
    return events
