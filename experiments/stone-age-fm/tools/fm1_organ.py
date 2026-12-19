"""Audition a RAM-only organ or isolate two program 0 operators on the FM1."""
import argparse
import time
from pathlib import Path

import rtmidi

from engine import GAP, play
from fm1 import pick, seconds
from organ import edit, load

LEVELS = (16, 37, 58, 79, 100, 121)
PAIRS = {"a": (37, 58), "b": (79, 100)}


def audition(compare=False, hold=None):
    events = load(GAP)
    start = events[-1][0] + 1000
    if hold is not None:
        return events, start + round(hold * 1000)
    chord = (48, 55, 60, 64)
    for status, velocity, delay in ((0x90, 64, 0), (0x80, 0, 3000)):
        for i, pitch in enumerate(chord):
            events.append((start + delay + i * GAP, (status, pitch, velocity)))
    if compare:
        notes = [(t + 4500, msg) for t, msg in events if t >= start]
        events.append((start + 3800, edit(100, 77)))
        events.extend(notes)
        start += 4500
    return events, start + 3700


def after_load(events, clock=time.monotonic):
    """Keep BLE scheduling drift from consuming the post-load pause."""
    origin = clock()
    delay = 0
    for t, message in events:
        yield t + delay, message
        if message[:5] == bytes.fromhex("F0 43 10 01 1A"):  # last name byte
            delay = max(0, (clock() - origin) * 1000 - t)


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
            play(after_load(events), end, port, logfile)
        finally:
            port.close_port()


if __name__ == "__main__":
    main()
