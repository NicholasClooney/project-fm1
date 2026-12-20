"""Offline M61 full-lto in-place expansion audit. Never emit or run an image."""
import argparse
import struct
import sys
from binascii import crc_hqx
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, 'ble-boot/m53-boot/rf-study')
from pack import pack

PRIVATE = 29696
STARTUP = 160
RESIDENT = 44 + 216 + 4
RAW = 20288
BSS = 1656
IMAGE_SHA = '14e67e389dd8e6b14d3a5e2597091421a3e9f8f72233eea530ad30a55b6416ae'


def image(elf):
    """Reconstruct only the pinned allocated ELF32 PROGBITS, with zero gaps."""
    if elf[:6] != b'\x7fELF\x01\x01':
        raise ValueError('expected little-endian ELF32')
    table, = struct.unpack_from('<I', elf, 32)
    stride, count, names = struct.unpack_from('<HHH', elf, 46)
    if stride != 40 or not 0 < names < count or table+stride*count > len(elf):
        raise ValueError('invalid section table')
    _, kind, _, _, offset, size = struct.unpack_from('<6I', elf, table+names*stride)
    if kind != 3 or offset+size > len(elf):
        raise ValueError('invalid section names')
    strings = bytes(elf[offset:offset+size])
    required = {b'.bss': (0x1c02000+RAW, BSS), b'.payload': (0x1c30000, 90112)}
    raw = bytearray(RAW)
    for i in range(count):
        name, kind, flags, addr, offset, size = struct.unpack_from('<6I', elf, table+i*stride)
        start = addr - 0x1c02000
        if kind == 8:
            end = strings.find(b'\0', name)
            if end < 0 or flags != 3 or required.pop(strings[name:end], None) != (addr, size):
                raise ValueError('unexpected NOBITS section')
        elif not flags & 2:
            continue
        elif kind == 1 and 0 <= start <= RAW-size and offset+size <= len(elf):
            raw[start:start+size] = elf[offset:offset+size]
        else:
            raise ValueError('unexpected allocated section')
    if required:
        raise ValueError('missing NOBITS section')
    if sha256(raw).hexdigest() != IMAGE_SHA:
        raise ValueError('expected M61 full-lto image and BSS')
    return raw


def decode(stream, size, limit=PRIVATE-RESIDENT):
    """Simulate one shared arena. limit is the exclusive resident boundary."""
    if not 0 < size <= limit-STARTUP or not 6 <= len(stream) <= limit-STARTUP or limit > PRIVATE:
        raise ValueError('arena bounds')
    ram = bytearray(limit)
    src = limit-len(stream)
    ram[src:] = stream
    length, expected, crc = struct.unpack_from('<HHH', ram, src)
    if length != len(stream) or expected != size:
        raise ValueError('header')
    src += 6
    dst = STARTUP
    end = dst+size
    minimum = None
    while src < limit:
        token = ram[src]
        src += 1
        count = (token & 127)+1
        back = 0
        if token >= 128:
            if src == limit:
                raise ValueError('missing distance')
            back = ram[src]+1
            src += 1
            if back > dst-STARTUP:
                raise ValueError('invalid distance')
        elif count > limit-src:
            raise ValueError('short literal')
        if count > end-dst:
            raise ValueError('output overflow')
        for _ in range(count):
            if back:
                value = ram[dst-back]
            else:
                value = ram[src]
                src += 1
            if dst >= src:
                raise ValueError('unread source collision')
            ram[dst] = value
            dst += 1
            if src < limit:
                gap = src-dst
                minimum = gap if minimum is None else min(minimum, gap)
    if dst != end:
        raise ValueError('short output')
    body = ram[STARTUP:end]
    if crc_hqx(body, 0) != crc:
        raise ValueError('CRC mismatch')
    return body, minimum


def audit(path):
    body = image(path.read_bytes())[STARTUP:]
    stream = pack(body)
    limit = PRIVATE-RESIDENT
    result, gap = decode(stream, len(body), limit)
    if result != body or RAW+BSS > limit:
        raise ValueError('image mismatch or BSS overflow')
    print('stream SHA256', sha256(stream).hexdigest())
    print(f'stream {len(stream)} [{limit-len(stream)}, {limit}), output [{STARTUP}, {RAW})')
    print(f'min unread gap {gap}, EOF gap {limit-RAW}, after BSS {limit-RAW-BSS}')
    for i in range(len(stream)):
        try:
            decode(stream[:i], len(body))
        except ValueError:
            continue
        raise ValueError(f'accepted truncation at {i}')
    for i in (0, 2, 4, 6, 7):
        bad = bytearray(stream)
        bad[i] ^= 128
        try:
            decode(bad, len(body))
        except ValueError:
            continue
        raise ValueError(f'accepted mutation at {i}')
    print('byte comparison passed, all truncations and five mutations rejected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    try:
        audit(parser.parse_args().elf)
    except (OSError, ValueError, struct.error) as exc:
        parser.error(str(exc))
