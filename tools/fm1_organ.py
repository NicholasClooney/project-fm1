"""Audition a RAM-only organ or isolate two program 0 operators on the FM1."""
import argparse
from pathlib import Path

import rtmidi

from engine import GAP, play
from fm1 import pick, seconds, validate

LEVELS = (16, 37, 58, 79, 100, 121)
PAIRS = {"a": (37, 58), "b": (79, 100)}


def edit(address, value):
    message = bytes((0xF0, 0x43, 0x10, address // 128, address % 128, value, 0xF7))
    validate(message, False)
    return message


# OP6 .. OP1: coarse ratio (0 means 1/2), level, detune.
DRAWBARS = ((0, 74, 7), (1, 80, 7), (1, 69, 8),
            (2, 70, 6), (3, 61, 7), (4, 55, 8))


def organ_edits():
    """Send after PC, before FX and notes. All six operators in parallel."""
    for address, value in ((134, 31), (135, 0), (139, 0), (140, 0), (144, 24)):
        yield edit(address, value)
    for address in range(130, 134):
        yield edit(address, 50)  # flat pitch envelope
    for op, (coarse, level, detune) in enumerate(DRAWBARS):
        # Fast rates, sustain at full level until key-up. Zero scaling depths.
        values = (94, 99, 99, 80, 99, 99, 99, 0,
                  50, 0, 0, 0, 0, 0, 0, 2, level, 0, coarse, 0, detune)
        for offset, value in enumerate(values):
            yield edit(21 * op + offset, value)


def audition(compare=False, hold=None):
    events = [(0, (0xC0, 1)), (100, (0xC0, 0))]
    for i, message in enumerate(organ_edits()):
        events.append((200 + i * GAP, message))
    start = events[-1][0] + 500
    if hold is not None:
        return events, start + round(hold * 1000)
    for pitch, delay in ((38, 0), (45, 1100), (50, 2200)):
        events.append((start + delay, (0x90, pitch, 64)))
    for i, pitch in enumerate((50, 45, 38)):
        events.append((start + 6200 + i * 150, (0x80, pitch, 0)))
    if compare:
        notes = [(t + 7500, msg) for t, msg in events if t >= start]
        events.append((start + 7100, edit(100, 77)))  # raise only the third harmonic
        events.extend(notes)
        start += 7500
    return events, start + 7300


def probe(pair):
    events = [(0, (0xC0, 1)), (100, (0xC0, 0)),
              (300, (0x90, 60, 80)), (1200, (0x80, 60, 0))]
    events.extend((1400, edit(address, 0)) for address in LEVELS)
    for t, address in zip((2300, 4300), PAIRS[pair]):
        events.extend([(t - 150, edit(address, 90)), (t, (0x90, 60, 80)),
                       (t + 900, (0x80, 60, 0)), (t + 1100, edit(address, 0))])
    return events, 5700


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--probe", choices=PAIRS, help="isolate 37/58 (a) or 79/100 (b)")
    mode.add_argument("--hold", type=seconds, metavar="SECONDS",
                      help="leave the voice ready for another player without sounding notes")
    mode.add_argument("--compare", action="store_true", help="repeat with a stronger third harmonic")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    events, end = probe(args.probe) if args.probe else audition(args.compare, args.hold)
    if args.dry_run:
        play(events, end)
        return

    port = rtmidi.MidiOut()
    index = pick(port.get_ports(), "FM-1_BLE")
    Path("logs").mkdir(exist_ok=True)
    with Path("logs/midi.jsonl").open("a", encoding="utf-8") as logfile:
        port.open_port(index)
        try:
            play(events, end, port, logfile)
        finally:
            port.close_port()


if __name__ == "__main__":
    main()
