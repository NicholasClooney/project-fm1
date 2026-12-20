"""Audit the isolated links and price a separate bounded LZ stream."""
from binascii import crc_hqx
from pathlib import Path
import struct
import subprocess
import sys

root = Path(sys.argv[1])


def audit(name, base):
    raw = (root / (name + '.raw')).read_bytes()
    elf = (root / (name + '.elf')).read_bytes()
    obj = 'unpack' if name == 'resident' else 'path'
    if name.split('-')[0] in ('cal', 'service', 'bus'):
        obj = name.split('-')[0]
    src = obj if obj in ('path', 'unpack') else 'bus'
    assert (root / (obj + '.d')).read_text().split() == [
        str(root / (obj + '.o')) + ':', 'm53/rf-study/' + src + '.c']
    inputs = {line.split()[4].partition(':')[0]
              for line in (root / (name + '.map')).read_text().splitlines()
              if '.o:(' in line}
    assert inputs == {str(root / (obj + '.o'))}
    end = base
    loaded = bytearray(len(raw))
    for line in (root / (name + '.sections')).read_text().splitlines():
        fields = line.partition(']')[2].split()
        if len(fields) != 10 or 'A' not in fields[6]:
            continue
        sec, kind = fields[:2]
        addr, off, size = (int(x, 16) for x in fields[2:5])
        assert end <= addr and sec in ('.text', '.rodata', '.bss')
        end = addr + size
        if sec == '.bss':
            assert kind == 'NOBITS'
        else:
            assert kind == 'PROGBITS'
            loaded[addr-base:end-base] = elf[off:off+size]
    assert raw and end >= base + len(raw) and loaded == raw and end <= 0x1c09400
    asm = (root / (name + '.asm')).read_text()
    assert '<unknown>' not in asm
    allowed = 'half field column get idle bbp sample select_bank restart pause_us detector bank'.split()
    assert all(any('<'+fn+'>' in line for fn in allowed) for line in asm.splitlines() if 'call' in line)
    print(name, len(raw), 'RAM', end-base)
    return raw


def pack(data):
    stream = bytearray()
    literals = bytearray()

    def flush():
        if literals:
            stream.append(len(literals)-1)
            stream.extend(literals)
            literals.clear()

    pos = 0
    while pos < len(data):
        best = distance = 0
        for back in range(1, min(256, pos)+1):
            n = 0
            while n < min(128, len(data)-pos) and data[pos+n] == data[pos+n-back]:
                n += 1
            if n > best:
                best, distance = n, back
        if best >= 3:
            flush()
            stream.extend((127+best, distance-1))
            pos += best
        else:
            literals.append(data[pos])
            pos += 1
            if len(literals) == 128:
                flush()
    flush()
    return struct.pack('<HHH', len(stream)+6, len(data), crc_hqx(data, 0)) + stream


audit('direct', 0x1c02000)
resident = audit('resident', 0x1c02000)
stream = pack(audit('expanded', 0x1c03000))
total = (len(resident)+3 & ~3) + len(stream)
assert total <= 0x1000
print('stream including header', len(stream), 'packed', total)
(root / 'stream').write_bytes(stream)
subprocess.run([root / 'check', root / 'stream', root / 'expanded.raw'], check=True)

# Force overlapping copies and both token length limits.
fixture = bytes(range(128)) + b'x'*513
(root / 'fixture').write_bytes(fixture)
(root / 'repeat').write_bytes(pack(fixture))
subprocess.run([root / 'check', root / 'repeat', root / 'fixture'], check=True)

for mode in ('cal', 'service', 'bus'):
    audit(mode, 0x1c02000)
    out = mode + '-out'
    payload = pack(audit(out, 0x1c03000))
    cost = ((len(resident)+3) & ~3) + len(payload)
    assert cost <= 4096
    print(mode, 'stream', len(payload), 'packed', cost)
    (root / mode).write_bytes(payload)
    subprocess.run([root / 'check', root / mode, root / (out+'.raw')], check=True)
