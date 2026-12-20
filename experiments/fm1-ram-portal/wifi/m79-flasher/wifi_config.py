"""Make the flasher's Wi-Fi config record from a wifi.txt, for an app MB loads from flash.

    python3 -B wifi/m79-flasher/wifi_config.py WIFI_TXT --out SECTOR.bin
    python3 -B wifi/m79-flasher/wifi_config.py WIFI_TXT --app flasher.app --out SLOT.bin

SECTOR.bin is the 4096-byte sector for 0xD8000 (record, then 0xFF). SLOT.bin is the whole
128 KiB slot image for 0xB9000: the app, 0xFF padding, the config sector. MB pins only the app's
length and SHA-256, so the pin is the same with or without the sector. The record format is in
config.rs. The output holds the Wi-Fi password in clear: keep it under a gitignored folder
(scratch/), never commit it. Takes the wifi.txt path as an argument; same lines as launch.py.
"""
import argparse
import os
from pathlib import Path
import struct
import zlib

SLOT, SLOT_END, CONFIG_AT, SECTOR = 0xB9000, 0xD9000, 0xD8000, 4096
MAGIC = b"FM1WCFG1"


def parse(text):
    fields = {}
    for line in text.splitlines():
        if not line or line.startswith(b"#"):
            continue
        k, sep, v = line.partition(b"=")
        if not sep or k not in (b"ssid", b"password") or k in fields or any(c < 32 or c > 126 for c in v):
            raise ValueError("Use one ssid and password line in printable ASCII")
        fields[k] = v
    ssid, key = fields.get(b"ssid", b""), fields.get(b"password", b"")
    if not 1 <= len(ssid) <= 32 or not (len(key) == 0 or 8 <= len(key) <= 63):
        raise ValueError("Expected SSID 1-32 and WPA2 password 8-63 bytes (or empty for open)")
    return ssid, key


def record(ssid, key):
    body = MAGIC + bytes([1, len(ssid), len(key), 0]) + ssid.ljust(33, b"\0") + key.ljust(64, b"\0")
    return body + struct.pack("<I", zlib.crc32(body))


def sector(ssid, key):
    return record(ssid, key).ljust(SECTOR, b"\xff")


def slot(app, ssid, key):
    room = CONFIG_AT - SLOT
    if not 16 <= len(app) <= room:
        raise ValueError(f"app must be 16 to {room} bytes so the config sector stays clear")
    return app.ljust(room, b"\xff") + sector(ssid, key)


def write_private(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(path, 0o600)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("wifi_txt", type=Path)
    p.add_argument("--app", type=Path, help="flasher APP1 file: write the whole slot image")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        ssid, key = parse(args.wifi_txt.read_bytes())
        data = slot(args.app.read_bytes(), ssid, key) if args.app else sector(ssid, key)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Not written: {error}")
    write_private(args.out, data)
    print(f"wrote {args.out} ({len(data)} bytes, mode 600). "
          + (f"app is {args.app.stat().st_size} bytes: pin that length. Flash at {SLOT:#x}."
             if args.app else f"Flash at {CONFIG_AT:#x}."))


if __name__ == "__main__":
    main()
