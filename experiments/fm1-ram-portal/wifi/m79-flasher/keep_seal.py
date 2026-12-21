"""Seal a keep-variant flasher app (M81), after the build and before the pin.

    python3 -B wifi/m79-flasher/keep_seal.py IN.app OUT.app --data OFFSET:LENGTH

The keep variants write their own file to flash. The running copy in RAM differs from the file
in a few `.data` bytes, and its trailer is zeroed by the app's `.bss` clear, so the app proves
its restored copy is the file with a CRC-32. This tool (1) fills the `FM1-FIXUP` array with the
offset, length and bytes of `.data` (from the map: `--data`), the pristine copy the app puts back
over the running `.data`, then (2) sets the 4 bytes after the marker
`FM1-SEAL` so that the CRC-32 (zlib) of the body (the file without its 8-byte trailer, reinstall
record zero) is `SEAL`, then rewrites the APP1 trailer's CRC-16. Run it on the built app; pin
the sealed file. Offline, standard library only.
"""
import re
import sys
import zlib

SEAL = 0x4B314D46  # keep.rs SEAL
MARK = b"FM1-SEAL"
TAG = b"FM1-REINSTALL-V1"
FIXUP = b"FM1-FIXUP"  # then 7 zeros: the 16-byte header, u32 offset, u32 length, 256 bytes
FIXUP_MAX = 256


def crc16(data, crc=0):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def trailer(body):
    return b"APP1" + crc16(body).to_bytes(2, "little") + bytes([1, 1])


def once(body, pattern):
    hits = [m.start() for m in re.finditer(re.escape(pattern), body)]
    if len(hits) != 1:
        raise ValueError(f"{pattern!r} found {len(hits)} times, expected once")
    return hits[0]


def force_word(body, at):
    """The 4 bytes at `at` that make crc32(body) == SEAL (GF(2) elimination)."""
    def crc_with(word):
        return zlib.crc32(body[:at] + word.to_bytes(4, "little") + body[at + 4:])
    base = crc_with(0)
    basis = []  # (delta, word) with distinct leading bits
    for i in range(32):
        basis.append([crc_with(1 << i) ^ base, 1 << i])
    target, word = SEAL ^ base, 0
    rows = []
    for delta, w in basis:
        for r, rw in rows:
            if delta ^ r < delta:
                delta, w = delta ^ r, w ^ rw
        if delta:
            rows.append((delta, w))
            rows.sort(reverse=True)
    for r, rw in rows:
        if target ^ r < target:
            target, word = target ^ r, word ^ rw
    if target:
        raise ValueError("cannot reach the seal")
    return word


def seal(app, data):
    """`data` is (offset, length) of `.data` in the file."""
    body, tail = app[:-8], app[-8:]
    if tail != trailer(body):
        raise ValueError("input is not an APP1 file with a good trailer")
    if len(body) % 4:
        raise ValueError("body length must be a multiple of 4")
    once(body, TAG + bytes(16))  # present once and zero: the record a phone patches
    off, n = data
    if not 0 <= n <= FIXUP_MAX or off < 0 or off + n > len(body):
        raise ValueError("bad .data range")
    fix = once(body, FIXUP + bytes(7 + 8 + FIXUP_MAX))
    at = once(body, MARK + bytes(4)) + len(MARK)
    req = once(body, TAG + bytes(16))
    if not (off <= req and req + 32 <= off + n):
        raise ValueError("the request record must be inside .data")
    copy = bytearray(body[off:off + n])
    copy[req - off:req - off + 32] = bytes(32)  # the tag stays once in the file; the app skips this span
    body = (body[:fix + 16] + off.to_bytes(4, "little") + n.to_bytes(4, "little")
            + bytes(copy) + bytes(FIXUP_MAX - n) + body[fix + 24 + FIXUP_MAX:])
    word = force_word(body, at)
    body = body[:at] + word.to_bytes(4, "little") + body[at + 4:]
    assert zlib.crc32(body) == SEAL
    return body + trailer(body)


def sealed(app):
    return zlib.crc32(app[:-8]) == SEAL and app[-8:] == trailer(app[:-8])


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[3] != "--data":
        raise SystemExit(__doc__)
    off, n = (int(x, 0) for x in sys.argv[4].split(":"))
    data = seal(open(sys.argv[1], "rb").read(), (off, n))
    open(sys.argv[2], "wb").write(data)
    print(f"sealed {len(data)} B, crc32 {zlib.crc32(data[:-8]):#010x}")
