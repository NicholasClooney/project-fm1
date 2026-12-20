"""A synthetic package in the layout of the real Tidepool Sleep 3 .fwsc (no real bytes): identity
FM-1_8600, M-VAVE head fields, flash.bin (alloc = size) plus ota.bin, 0xFF padding.
The app bytes are phase3's, so its oracle applies. Usage: fixture_real.py [case]"""
from binascii import crc_hqx
from struct import pack_into
import sys

sys.path.insert(0, "wifi/phase3")
import fixture  # noqa: E402

END = 0x93000
OTA = 0x35ab


def ota():
    return bytes((i * 7 + 3) & 255 for i in range(OTA))


def package(case="", identity=b"FM-1_8600"):
    raw = b"\x33" * 0x4000 + fixture.app()
    stream = ota()
    entries = bytearray()
    flash = bytearray(80)
    pack_into("<HHH2xIII", flash, 0, 0, 0, crc_hqx(raw, 0), 0x400, END, END)
    flash[64:73] = b"flash.bin"
    otae = bytearray(80)
    size = {"ota-zero": 0, "ota-huge": 0x30000}.get(case, OTA)
    pack_into("<HHH2xIII", otae, 0, {"ota-type": 0x65}.get(case, 0x64), 1,
              crc_hqx(stream, 0) ^ (case == "ota-crc"),
              {"ota-offset": 0x93420}.get(case, 0x400 + END), size,
              {"ota-alloc": size}.get(case, (size + 31) & ~31))
    otae[64:71] = b"ota.bin" if case != "ota-name" else b"ota.biX"
    if case == "flash-alloc":
        pack_into("<I", flash, 16, END + 4096)
    count = {"one": 1, "three": 3}.get(case, 2)
    entries = fixture.enc(bytes(flash))
    if count >= 2:
        entries += fixture.enc(bytes(otae))
    if count == 3:
        entries += fixture.enc(bytes(otae))
    total = 0x400 + END + (OTA if count >= 2 else 0) + (OTA if count == 3 else 0)
    total += {"total-long": 1, "total-short": -1}.get(case, 0)
    head = bytearray(64)
    pack_into("<HIHHI", head, 2, crc_hqx(entries, 0), total, count, 4, 0x200)
    head[16:22] = b"AC791N"
    if case == "head-junk":
        head[40] = 1
    if case == "head-fields":
        head[10] = 5
    pack_into("<H", head, 0, crc_hqx(head[2:], 0))
    image = (fixture.enc(bytes(head)) + entries).ljust(0x400, b"\xff")
    if case == "pad-junk":
        image = image[:500] + b"\x55" + image[501:]
    body = image + raw + (stream if count >= 2 else b"") + (stream if count == 3 else b"")
    if case == "extra":
        body += b"\0"
    if case == "truncated":
        body = body[:-1]
    prefix = 20
    marks = [(c + i + 1) & 255 for i, c in enumerate(identity)]
    marks += [0x7d] * (prefix - len(marks))
    # Weave the identity markers in, as the real container does (47 data bytes, 1 marker).
    out = b"".join(body[i * 47:i * 47 + 47] + bytes([m]) for i, m in enumerate(marks))
    return out + body[prefix * 47:]


if __name__ == "__main__":
    case = sys.argv[1] if len(sys.argv) > 1 else ""
    ident = {"id-none": b"FM-1_", "id-long": b"FM-1_1234567", "id-board": b"SMK-37_1",
             "id-family": b"FM-2_015", "id-alpha": b"FM-1_8x00", "id-gap": b"FM-1_8"}.get(case, b"FM-1_8600")
    data = package(case, ident)
    if case == "id-gap":  # a digit after the first sentinel
        data = data[:7 * 48 + 47] + bytes([ord("9") + 8]) + data[7 * 48 + 48:]
    sys.stdout.buffer.write(data)
