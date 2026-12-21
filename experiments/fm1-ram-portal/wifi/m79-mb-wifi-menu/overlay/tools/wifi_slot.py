#!/usr/bin/env python3
"""The WIFI item's slot and pin (M79): rust/src/wifi_slot.rs is the one place they are written; this reads and writes it.

    wifi_slot.py show                 print SLOT, SLOT_SIZE, PIN_LEN and PIN_SHA256 as the build has them
    wifi_slot.py pin <app.bin>        trust this APP1 file: write its length and SHA-256 into wifi_slot.rs
    wifi_slot.py unpin                no app trusted (the menu item refuses)
    wifi_slot.py check <app.bin>      is this file the pinned one, and a well-formed APP1 for the slot (exit 0 or 1)

As a module: `read()` gives the constants, `check_file(data)` the problems with a file (empty if none).
"""
import hashlib
import re
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / 'rust' / 'src' / 'wifi_slot.rs'
APP_MAGIC = b'APP1'
APP_BOARD = 1
APP_FORMAT = 1


def crc16(data, r=0):
    for b in data:
        r ^= b << 8
        for _ in range(8):
            r = ((r << 1) ^ (0x1021 if r & 0x8000 else 0)) & 0xFFFF
    return r


def read(path=SOURCE):
    text = Path(path).read_text()
    num = lambda name: int(re.search(rf'pub const {name}: u32 = ([0-9a-fx_]+);', text).group(1).replace('_', ''), 0)
    block = re.search(r'pub const PIN_SHA256: \[u8; 32\] = \[(.*?)\];', text, re.S).group(1)
    sha = bytes(int(x, 16) for x in re.findall(r'0x([0-9a-fA-F]{2})', block))
    assert len(sha) == 32
    slots = [int(x, 0) for x in re.search(r'pub const SLOTS: \[u8; \d+\] = \[(.*?)\];', text).group(1).split(',') if x.strip()]
    return {'SLOTS': slots, 'SLOT': num('SLOT'), 'SLOT_SIZE': num('SLOT_SIZE'), 'PIN_LEN': num('PIN_LEN'), 'PIN_SHA256': sha}


def check_file(data, slot=None):
    """What is wrong with `data` as the app for the slot: bounds, the trailer, its CRC."""
    c = slot or read()
    problems = []
    if not 16 <= len(data) <= c['SLOT_SIZE']:
        problems.append(f"length {len(data)} is outside 16..{c['SLOT_SIZE']}")
        return problems
    if c['SLOT'] + len(data) > 0x10_0000:
        problems.append('past the end of a 1 MiB flash')
    t = data[-8:]
    if t[:4] != APP_MAGIC or t[6] != APP_BOARD or t[7] != APP_FORMAT:
        problems.append('trailer is not APP1, board 1, format 1')
    if int.from_bytes(t[4:6], 'little') != crc16(data[:-8]):
        problems.append('trailer CRC does not match the body')
    return problems


def write_pin(length, digest, path=SOURCE):
    text = Path(path).read_text()
    text = re.sub(r'(pub const PIN_LEN: u32 = )[0-9a-fx_]+;', rf'\g<1>{length};', text)
    rows = ''.join('    ' + ', '.join(f'0x{b:02x}' for b in digest[i:i + 16]) + ',\n' for i in (0, 16))
    text = re.sub(r'(pub const PIN_SHA256: \[u8; 32\] = \[\n).*?(\];)', lambda m: m.group(1) + rows + m.group(2), text, flags=re.S)
    Path(path).write_text(text)


def main(argv):
    if len(argv) >= 2 and argv[1] == 'show':
        c = read()
        print(f"SLOT       0x{c['SLOT']:06X}\nSLOTS      {' '.join(f'0x{s * 4096:06X}' for s in c['SLOTS'])}\nSLOT_SIZE  0x{c['SLOT_SIZE']:X}\nPIN_LEN    {c['PIN_LEN']}\nPIN_SHA256 {c['PIN_SHA256'].hex()}")
    elif len(argv) == 3 and argv[1] in ('pin', 'check'):
        data = Path(argv[2]).read_bytes()
        problems = check_file(data)
        if problems:
            print('\n'.join(problems), file=sys.stderr)
            return 1
        digest = hashlib.sha256(data).digest()
        if argv[1] == 'pin':
            write_pin(len(data), digest)
            print(f'pinned {len(data)} bytes, sha256 {digest.hex()}')
        else:
            c = read()
            ok = c['PIN_LEN'] == len(data) and c['PIN_SHA256'] == digest
            print('pinned file' if ok else 'not the pinned file')
            return 0 if ok else 1
    elif len(argv) == 2 and argv[1] == 'unpin':
        write_pin(0, bytes(32))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
