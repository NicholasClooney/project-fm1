#!/usr/bin/env python3
"""Package the flasher app as the slot image for the Wi-Fi flasher v1.

Reads a built RAM app (flat binary with the 8-byte APP1 trailer, SPEC 11.8),
checks size, trailer and CRC16/XMODEM, writes the image and prints SHA-256 and
size. Output goes to scratch/m79/ (gitignored). Nothing is flashed.

  python3 tools/slot_image.py [APP] [--out PATH] [--pad]

APP defaults to APP_DEFAULT below. TODO(part 1): point it at the real flasher
build output once the flasher app lands under wifi/ (rebase on m79-wifi-flasher).
"""
import argparse, hashlib, struct, sys
from pathlib import Path

SLOT_START = 0xB9000          # Tidepool Sleep 3 slot, first supported target
SLOT_SIZE = 128 * 1024        # [0xB9000, 0xD9000), 32 sectors of 4 KiB
APP_MAX = 0x4FD80             # SPEC 11.8, counting the trailer
APP_DEFAULT = "wifi/phase2/recovery.app"   # TODO(part 1): flasher app output path
OUT_DEFAULT = "scratch/m79/slot.bin"


def crc16(data, state=0):
    for byte in data:
        state ^= byte << 8
        for _ in range(8):
            state = ((state << 1) ^ (0x1021 if state & 0x8000 else 0)) & 0xFFFF
    return state


def check_app(app):
    """Return the trailer's board byte, or raise ValueError."""
    if not 16 <= len(app) <= APP_MAX:
        raise ValueError(f"{len(app)} bytes, need 16..{APP_MAX}")
    if len(app) > SLOT_SIZE:
        raise ValueError(f"{len(app)} bytes do not fit the {SLOT_SIZE} byte slot")
    magic, crc, board, fmt = struct.unpack("<4sHBB", app[-8:])
    if magic != b"APP1":
        raise ValueError("missing APP1 trailer")
    if board != 1 or fmt != 1:
        raise ValueError(f"trailer board {board} format {fmt}, need board 1 (FM-1) format 1")
    if crc16(app[:-8]) != crc:
        raise ValueError("trailer CRC16 does not match the body")
    return board


def build(app, pad=False):
    check_app(app)
    return app + b"\xff" * (SLOT_SIZE - len(app)) if pad else app


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("app", nargs="?", default=APP_DEFAULT)
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--pad", action="store_true", help="pad with 0xFF to the full 128 KiB slot")
    a = ap.parse_args(argv)
    try:
        app = Path(a.app).read_bytes()
    except OSError as e:
        sys.exit(f"cannot read {a.app}: {e}")
    try:
        image = build(app, a.pad)
    except ValueError as e:
        sys.exit(f"{a.app}: {e}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(image)
    sectors = -(-len(image) // 4096)
    print(f"app   {a.app}: {len(app)} bytes sha256 {hashlib.sha256(app).hexdigest()}")
    print(f"slot  {out}: {len(image)} bytes sha256 {hashlib.sha256(image).hexdigest()}")
    print(f"slot range [{SLOT_START:#x}, {SLOT_START + SLOT_SIZE:#x}), {sectors} of 32 sectors used")


if __name__ == "__main__":
    main()
