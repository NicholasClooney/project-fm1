# SPDX-License-Identifier: MIT
"""Synthetic inputs and whole-array oracle for the host rehearsal."""
from binascii import crc_hqx
from struct import pack_into
import sys


def expected() -> bytes:
    # Derive each physical byte independently of package layout and app().
    return bytes(((at >> 12) + at) & 255 if 0x4000 <= at < 0x93000 else 0xa5
                 for at in range(1 << 20))


def app():
    return b''.join(bytes((n + i) % 256 for i in range(256)) * 16
                    for n in range(4, 147))


def enc(data):
    state = 0xffff
    out = bytearray()
    for b in data:
        out.append(b ^ (state & 255))
        state = ((state << 1) ^ (0x1021 if state & 0x8000 else 0)) & 65535
    return bytes(out)


def package(case='') -> bytes:
    raw = b'\x33' * 0x4000 + app()
    entry = bytearray(80)
    kind = {'ota': 100, 'resource': 101, 'extra': 102}.get(case, 0)
    offset = {'overflow': 0xffffffff, 'overlap': 64, 'unaligned': 1025}.get(case, 1024)
    size = {'unknown': 0, 'short': 0x92000, 'protected': 0x94000,
            'partial': 0x92fff}.get(case, len(raw))
    pack_into('<HHH2xII', entry, 0, kind, int(case == 'index'), crc_hqx(raw, 0), offset, size)
    if case == 'address':
        pack_into('<I', entry, 20, 0x93000)
    entry[64:73] = b'flash.bin'
    if case == 'name':
        entry[-1] = 1
    stored = enc(entry)
    head = bytearray(64)
    total = 1024 + len(raw)
    pack_into('<HIH', head, 2, crc_hqx(stored, 0), total + (case == 'length'), 1 + (case == 'multi'))
    pack_into('<H', head, 0, crc_hqx(head[2:], 0))
    image = (enc(head) + stored).ljust(1024, b'\0')
    markers = bytes(c+i+1 for i, c in enumerate(b'FM-1_015')) + b'}' * 12
    return b''.join(image[i*47:i*47+47] + bytes([m]) for i, m in enumerate(markers)) + image[940:] + raw


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    sys.stdout.buffer.write(expected() if mode == 'oracle' else package(mode))
