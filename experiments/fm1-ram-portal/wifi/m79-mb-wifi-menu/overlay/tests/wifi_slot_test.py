#!/usr/bin/env python3
"""tools/wifi_slot.py: the slot constants are read from rust/src/wifi_slot.rs, a pin round-trips, bad files are named."""
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import wifi_slot as w


def app(n):
    f = bytearray((i * 13 + 5) % 256 for i in range(n))
    f[-8:-4] = b'APP1'
    f[-4:-2] = w.crc16(f[:-8]).to_bytes(2, 'little')
    f[-2] = f[-1] = 1
    return bytes(f)


def main():
    c = w.read()
    assert c['SLOT'] == 0xB9000 and c['SLOT_SIZE'] == 0x20000 and c['SLOT'] % 4096 == 0, c
    assert c['SLOT'] + c['SLOT_SIZE'] <= 0xDC000, 'the slot must end before the panel data'
    assert c['SLOTS'][0] == c['SLOT'] // 4096, 'the first candidate is the fixed slot'
    assert c['SLOTS'] == [0xB9, 0xBD, 0xCC, 0xCE], c['SLOTS']
    for s in c['SLOTS']:
        assert 0x4000 <= s * 4096 < 0xDC000, 'a candidate must be inside the app area, before the panel data'
    assert c['PIN_LEN'] == 0 and c['PIN_SHA256'] == bytes(32), 'the committed source pins nothing'
    assert w.crc16(b'123456789') == 0x31C3  # CRC-16/XMODEM
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / 'wifi_slot.rs'
        shutil.copy(w.SOURCE, copy)
        data = app(4099)
        w.write_pin(len(data), hashlib.sha256(data).digest(), copy)
        r = w.read(copy)
        assert r['PIN_LEN'] == 4099 and r['PIN_SHA256'] == hashlib.sha256(data).digest(), r
        assert r['SLOT'] == c['SLOT']
        w.write_pin(0, bytes(32), copy)
        assert w.read(copy) == c
    assert w.check_file(app(16)) == [] and w.check_file(app(c['SLOT_SIZE'])) == []
    assert w.check_file(b'x' * 15) and w.check_file(b'x' * (c['SLOT_SIZE'] + 1))
    for at, v in [(-8, ord('X')), (-2, 2), (-1, 2)]:
        bad = bytearray(app(4099))
        bad[at] = v
        assert any('trailer' in p for p in w.check_file(bytes(bad))), at
    bad = bytearray(app(4099))
    bad[7] ^= 1
    assert any('CRC' in p for p in w.check_file(bytes(bad)))
    print('PASS: wifi slot constants, pin round trip, file checks')


main()
