#!/usr/bin/env python3
"""Package the flasher app as the slot image for the Wi-Fi flasher v1.

Reads a built RAM app (flat binary with the 8-byte APP1 trailer, SPEC 11.8),
checks size, trailer and CRC16/XMODEM, writes the image and prints SHA-256 and
size. Output goes to scratch/m79/ (gitignored). Nothing is flashed.

  python3 tools/slot_image.py [APP] --wifi WIFI_TXT [--out PATH]   full slot image
  python3 tools/slot_image.py [APP] --check                        only check the app

APP defaults to the write build of the flasher (wifi/m79-flasher/build.py --write).
With --wifi, the image is made by wifi/m79-flasher/wifi_config.py: the app, 0xFF
padding, then the 4 KiB Wi-Fi config sector at 0xD8000. That image holds the Wi-Fi
password in clear: it stays in gitignored scratch/, mode 600, never committed.
Without --wifi, the image is the app plus padding only (no config; the WIFI item's
app would have no network). The MB pin covers the app only, not the config.
"""
import argparse, hashlib, os, struct, subprocess, sys
from pathlib import Path

SLOT_START = 0xB9000          # Tidepool Sleep 3 slot, first supported target
SLOT_SIZE = 128 * 1024        # [0xB9000, 0xD9000), 32 sectors of 4 KiB
APP_MAX = 0x4FD80             # SPEC 11.8, counting the trailer
APP_DEFAULT = "scratch/m79-flasher/flasher-write.app"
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
    ap.add_argument("--wifi", help="wifi.txt: build the full slot image with the config sector")
    ap.add_argument("--check", action="store_true", help="only validate the app, write nothing")
    ap.add_argument("--no-pad", action="store_true", help="write the app verbatim, without 0xFF padding to 128 KiB")
    a = ap.parse_args(argv)
    try:
        app = Path(a.app).read_bytes()
    except OSError as e:
        sys.exit(f"cannot read {a.app}: {e}")
    try:
        image = build(app, not a.no_pad)
    except ValueError as e:
        sys.exit(f"{a.app}: {e}")
    if a.check:
        print(f"app   {a.app}: {len(app)} bytes sha256 {hashlib.sha256(app).hexdigest()} (valid APP1)")
        return
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.wifi:
        subprocess.run([sys.executable, "-B", "wifi/m79-flasher/wifi_config.py", a.wifi,
                        "--app", a.app, "--out", str(out)], check=True)
        image = out.read_bytes()
    else:
        out.write_bytes(image)
    os.chmod(out, 0o600)
    sectors = -(-len(image) // 4096)
    print(f"app   {a.app}: {len(app)} bytes sha256 {hashlib.sha256(app).hexdigest()}")
    print(f"slot  {out}: {len(image)} bytes sha256 {hashlib.sha256(image).hexdigest()}")
    print(f"slot range [{SLOT_START:#x}, {SLOT_START + SLOT_SIZE:#x}), {sectors} of 32 sectors used")


if __name__ == "__main__":
    main()
