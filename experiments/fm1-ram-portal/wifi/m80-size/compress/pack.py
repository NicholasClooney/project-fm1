"""Self-extracting packer for the M79 flasher (M80): turns a built flasher app into a smaller RAM app.

    TOOLCHAIN=... python3 -B wifi/m80-size/compress/pack.py APP.app --out scratch/m80/sfx-dry [--upkr PATH]

APP.app is a flat RAM app (payload plus the 8-byte APP1 trailer). The output `sfx.app` is a RAM app too:
stage A, the Upkr unpacker (sfx/unpack.c) and the pack, then a new trailer, so MB loads it unchanged
(its pin is then of this file; MB itself is not touched). Unpacking gives back the payload byte for byte.
Checks: the trailer CRC-16 of the input, the pack against a host build of the same unpacker and against
`upkr -d`, and the output's trailer. Nothing is written outside --out. Never commit the outputs.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import struct
import sys
import tempfile

HERE = Path(__file__).parent
SFX = HERE / "sfx"
APP_MAX = 0x4FD80
FLAGS = ["-target", "pi32v2", "-mcpu=r3", "-Oz", "-ffreestanding", "-fno-builtin", "-Wall", "-Werror"]


def crc16(data):
    """CRC-16/XMODEM, as bankcb.crc16 in m-bootloader."""
    crc = 0
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def split(app):
    payload, trailer = app[:-8], app[-8:]
    if trailer[:4] != b"APP1" or trailer[7] != 1 or struct.unpack_from("<H", trailer, 4)[0] != crc16(payload):
        raise ValueError("input is not a valid RAM app (trailer or CRC)")
    return payload, trailer[6], trailer[7]


def upkr(data, tool):
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d, "in"), Path(d, "out")
        src.write_bytes(data)
        subprocess.run([tool, "-9", "-p", "2", str(src), str(dst)], check=True, capture_output=True)
        return dst.read_bytes()


def host_unpack(pack, size, work):
    """Run sfx/unpack.c natively on the pack: the same source the device gets."""
    harness = work / "host.c"
    harness.write_text("""#include <stdio.h>
#include <stdlib.h>
typedef unsigned char u8; typedef unsigned u32;
u32 upkr_unpack(u8 *out, const u8 *src);
int main(int c, char **v) {
    FILE *f = fopen(v[1], "rb"); static u8 in[1 << 20]; size_t n = fread(in, 1, sizeof in, f); fclose(f);
    u8 *out = calloc(1, %d + 16); u32 got = upkr_unpack(out, in);
    fwrite(out, 1, got, stdout); return n == 0; }
""" % size)
    exe = work / "host"
    subprocess.run(["cc", "-O1", "-o", exe, harness, SFX / "unpack.c"], check=True)
    (work / "pack.bin").write_bytes(pack)
    return subprocess.run([exe, work / "pack.bin"], check=True, capture_output=True).stdout


def build(payload_pack, out, llvm, board, fmt):
    shutil.copy(SFX / "sfx.c", out); shutil.copy(SFX / "unpack.c", out)
    shutil.copy(SFX / "pack.S", out); shutil.copy(SFX / "sfx.ld", out)
    (out / "app.pack").write_bytes(payload_pack)
    clang, lld, objcopy = llvm / "bin/clang", llvm / "bin/ld.lld", llvm / "bin/llvm-objcopy"
    shutil.copy(SFX / "jump.S", out)
    subprocess.run([clang, "-target", "pi32v2", "-mcpu=r3", "-c", "jump.S", "-o", "jump.o"], cwd=out, check=True)
    for src in ("sfx.c", "unpack.c"):
        subprocess.run([clang, *FLAGS, "-c", src, "-o", src.replace(".c", ".o")], cwd=out, check=True)
    subprocess.run([clang, "-target", "pi32v2", "-mcpu=r3", "-c", "pack.S", "-o", "pack.o"], cwd=out, check=True)
    subprocess.run([lld, "--gc-sections", "-T", "sfx.ld", "-Map", "sfx.map", "-o", "sfx.elf",
                    "sfx.o", "jump.o", "unpack.o", "pack.o"], cwd=out, check=True)
    subprocess.run([objcopy, "-O", "binary", "-j", ".entry", "-j", ".sfx", "sfx.elf", "sfx.raw"], cwd=out, check=True)
    code = (out / "sfx.raw").read_bytes()
    app = code + b"APP1" + struct.pack("<HBB", crc16(code), board, fmt)
    if len(app) > APP_MAX:
        raise ValueError("self-extracting app too big")
    return code, app


def simulate(app, syms, payload, llvm, pack):
    """Model of what the device does with the file, on the host: MB loads it at 0x01C30000, stage A copies
    [lma, lma+size) to vma, the unpacker reads the pack from its linked address. Checks the file layout against
    the linker symbols and that source, copy and output never overlap before the output is complete."""
    ram, base = bytearray(0x50000), 0x1C30000
    ram[:len(app)] = app
    lma, vma, end, at = syms["__sfx_lma"], syms["__sfx_vma"], syms["__sfx_end"], syms["__sfx_pack"]
    size = end - vma
    ram[vma - base:vma - base + size] = ram[lma - base:lma - base + size]
    if ram[at - base:at - base + len(pack)] != pack:
        raise ValueError("the pack is not where stage A leaves it")
    if lma + size > base + len(app) - 8:
        raise ValueError("stage A would copy past the file")
    if not (base + len(app) <= vma and vma >= base + len(payload) and end < 0x1C7FD80):
        raise ValueError("the copy overlaps the file or the unpacked image")
    if lma != base + 0x28:
        print("note: stage A is", lma - base, "B")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("app")
    ap.add_argument("--out", required=True)
    ap.add_argument("--upkr", default="scratch/m80/official/bin/upkr")
    args = ap.parse_args()
    llvm = Path(os.environ["TOOLCHAIN"]).resolve()
    payload, board, fmt = split(Path(args.app).read_bytes())
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pack = upkr(payload, args.upkr)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        if host_unpack(pack, len(payload), d) != payload:
            raise ValueError("host unpack of the pack differs from the payload")
        ref = d / "ref"
        (d / "p").write_bytes(pack)
        subprocess.run([args.upkr, "-d", "-p", "2", d / "p", ref], check=True, capture_output=True)
        if ref.read_bytes() != payload:
            raise ValueError("upkr -d differs from the payload")
    code, app = build(pack, out, llvm, board, fmt)
    (out / "sfx.app").write_bytes(app)
    # Where the pack lands when stage A has copied it, against the app's own layout.
    sym = subprocess.check_output([llvm / "bin/llvm-nm", out / "sfx.elf"], text=True)
    syms = {line.split()[2]: int(line.split()[0], 16) for line in sym.splitlines()}
    high_end = syms["__sfx_end"]
    if not (0x1C30000 + len(payload) <= syms["__sfx_vma"] and high_end + 0x300 < 0x1C7FD80):
        raise ValueError("high part overlaps the unpacked image or the retained area")
    unpacker = syms["__sfx_pack"] - syms["__sfx_vma"] + (syms["__sfx_lma"] - 0x1C30000)
    simulate(app, syms, payload, llvm, pack)
    print(f"payload {len(payload)} B -> pack {len(pack)} B + stub {unpacker} B = file {len(app)} B "
          f"(saves {len(payload) + 8 - len(app)} B of {len(payload) + 8})")
    print(f"high part 0x{syms['__sfx_vma']:08X}..0x{high_end:08X}; sfx bss at 0x{high_end:08X}")
    print("sha256", hashlib.sha256(app).hexdigest(), "(never commit)")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Not packed: {error}")
