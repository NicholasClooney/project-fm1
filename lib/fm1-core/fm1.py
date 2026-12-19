"""Send and monitor MIDI on a paired FM1."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import threading
import time

import rtmidi


def seconds(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("expected a finite nonnegative number")
    return number


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    subs = {name: commands.add_parser(name) for name in
            ("list", "listen", "note", "chord", "cc", "pc", "send")}
    for p in [parser, *subs.values()]:
        p.add_argument("--port", default=argparse.SUPPRESS, help="port substring (FM-1_BLE)")
        p.add_argument("--gap-ms", type=seconds, default=argparse.SUPPRESS, help="minimum TX gap (35 ms)")
        p.add_argument("--tail", type=seconds, default=argparse.SUPPRESS, help="listen after TX (0.5 s)")
    parser.set_defaults(port="FM-1_BLE", gap_ms=35, tail=0.5)
    data = dict(type=int, choices=range(128), metavar="0..127")
    for name in ("note", "chord", "pc", "cc"):
        subs[name].add_argument("--ch", type=int, choices=range(1, 17), default=1)
    for name in ("note", "chord"):
        p = subs[name]
        p.add_argument("notes", nargs=1 if name == "note" else "+", **data)
        p.add_argument("--vel", default=100, **data)
        p.add_argument("--dur", type=seconds, default=1)
    subs["pc"].add_argument("program", **data)
    subs["cc"].add_argument("num", **data)
    subs["cc"].add_argument("val", **data)
    subs["listen"].add_argument("--secs", type=seconds)
    subs["send"].add_argument("hex", nargs="+")
    subs["send"].add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.cmd == "send":
        try:
            args.raw = bytes.fromhex(" ".join(args.hex))
            validate(args.raw, args.force)
        except ValueError as error:
            parser.error(f"refusing send: {error}")
    if args.cmd == "cc" and args.num == 121:
        parser.error("Reset All Controllers blocked")
    return args


def validate(msg, force):
    if not msg:
        raise ValueError("empty message")
    if msg[0] != 0xF0:
        kind = msg[0] >> 4
        if (kind not in (8, 9, 11, 12) or len(msg) != (2 if kind == 12 else 3)
                or any(b >= 128 for b in msg[1:])):
            raise ValueError("expected one note, CC, PC or SysEx message")
        if kind == 11 and msg[1] == 121:
            raise ValueError("Reset All Controllers blocked")
        return
    if len(msg) < 3 or msg[-1] != 0xF7 or any(b >= 128 for b in msg[1:-1]):
        raise ValueError("expected one complete 7-bit SysEx frame")
    if msg == bytes.fromhex("F0 00 32 45 00 00 00 40 7F F7"):
        return
    if msg.startswith(tuple(bytes.fromhex(prefix) for prefix in (
        "F0 22 24 35", "F0 35 59", "F0 00 32 45",
        "F0 41", "F0 43 10 4C 00 00 7E",
    ))):
        raise ValueError("protected firmware, write or reset family")
    if msg[1] in (0x7E, 0x7F) and msg[3:4] in (b"\x09", b"\x07"):
        raise ValueError("universal reset or file dump blocked")
    if msg[1] == 0x43:
        if msg[2] < 16:
            raise ValueError("Yamaha bulk data blocked")
        if 16 <= msg[2] < 32:
            if len(msg) != 7 or msg[3] * 128 + msg[4] > 154:
                raise ValueError("invalid FM1 parameter change")
            return
    if not force:
        raise ValueError("unknown SysEx, use --force only for verified safe messages")


def pick(ports, target):
    matches = [i for i, name in enumerate(ports) if target in name]
    if len(matches) != 1:
        raise SystemExit(f"Expected one port matching {target!r}, found {len(matches)}. Try list or --port.")
    return matches[0]


def main():
    args = arguments()
    midi_in, midi_out = rtmidi.MidiIn(), rtmidi.MidiOut()
    inputs, outputs = midi_in.get_ports(), midi_out.get_ports()
    if args.cmd == "list":
        for label, ports in (("Inputs", inputs), ("Outputs", outputs)):
            print(label, *ports, sep="\n  ")
        if sum(args.port in name for name in inputs) != 1:
            return

    Path("logs").mkdir(exist_ok=True)
    with Path("logs/midi.jsonl").open("a", encoding="utf-8") as logfile:
        lock = threading.Lock()

        def log(direction, message):
            with lock:
                event = dict(monotonic=time.monotonic(), wall=datetime.now(timezone.utc).isoformat(),
                             direction=direction, hex=bytes(message).hex(" ").upper())
                line = json.dumps(event)
                print(line, file=logfile, flush=True)
                print(line, flush=True)

        last = -math.inf

        def send(message):
            nonlocal last
            delay = last + args.gap_ms / 1000 - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            midi_out.send_message(list(message))
            last = time.monotonic()
            log("TX", message)

        midi_in.ignore_types(sysex=False, timing=True, active_sense=True)
        midi_in.set_callback(lambda event, _: log("RX", event[0]))
        try:
            midi_in.open_port(pick(inputs, args.port))
            if args.cmd == "list":
                return
            if args.cmd == "listen":
                if args.secs is None:
                    while True:
                        time.sleep(1)
                time.sleep(args.secs)
                return
            midi_out.open_port(pick(outputs, args.port))
            if args.cmd == "send":
                send(args.raw)
            elif args.cmd == "cc":
                send([0xB0 + args.ch - 1, args.num, args.val])
            elif args.cmd == "pc":
                send([0xC0 + args.ch - 1, args.program])
            else:
                active = []
                try:
                    for note in args.notes:
                        active.append(note)
                        send([0x90 + args.ch - 1, note, args.vel])
                    time.sleep(args.dur)
                finally:
                    for note in active:
                        send([0x80 + args.ch - 1, note, 0])
            time.sleep(args.tail)
        finally:
            midi_out.close_port()
            midi_in.close_port()
            midi_in.cancel_callback()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
