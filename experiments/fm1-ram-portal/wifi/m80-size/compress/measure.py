"""Packed sizes of the flasher images: Upkr (the MB codec), LZMA and zlib, whole and by part.

    python3 -B wifi/m80-size/compress/measure.py IMAGE.app [--map wifi.map] [--upkr PATH]

Read-only on the image. Prints bytes; writes nothing outside a temporary directory.
"""
import argparse
import lzma
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path


def call_filter(data):
    """pack_stage1.py's filter: relative 0xbfea calls made absolute (undone by the unpacker)."""
    out, at = bytearray(data), 0
    while at + 4 <= len(out):
        if out[at] == 0xBF and out[at + 1] == 0xEA:
            struct.pack_into("<H", out, at + 2, (struct.unpack_from("<H", out, at + 2)[0] + (at >> 1)) & 0xFFFF)
            at += 4
        else:
            at += 2
    return bytes(out)


def call_unfilter(data):
    out, at = bytearray(data), 0
    while at + 4 <= len(out):
        if out[at] == 0xBF and out[at + 1] == 0xEA:
            struct.pack_into("<H", out, at + 2, (struct.unpack_from("<H", out, at + 2)[0] - (at >> 1)) & 0xFFFF)
            at += 4
        else:
            at += 2
    return bytes(out)


def upkr(data, tool, parity=2, level=9):
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d, "in"), Path(d, "out")
        src.write_bytes(data)
        subprocess.run([tool, f"-{level}", "-p", str(parity), str(src), str(dst)], check=True, capture_output=True)
        return dst.read_bytes()


def lzma1(data, lc=2, lp=1, pb=1):
    f = [{"id": lzma.FILTER_LZMA1, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": 1 << 17, "lc": lc, "lp": lp, "pb": pb}]
    return len(lzma.compress(data, format=lzma.FORMAT_RAW, filters=f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--upkr", default="scratch/m80/official/bin/upkr")
    args = ap.parse_args()
    data = Path(args.image).read_bytes()
    assert call_unfilter(call_filter(data)) == data
    print(f"image {len(data)} B")
    for name, d in (("plain", data), ("call-filtered", call_filter(data))):
        row = {f"upkr-p{p}": len(upkr(d, args.upkr, p)) for p in (1, 2, 4)}
        row.update(lzma1=lzma1(d), zlib9=len(zlib.compress(d, 9)))
        print(f"{name:14}", row)


if __name__ == "__main__":
    main()
