"""Run from fm1-ram-portal with LLVM bin directory and M61 joint output."""
import binascii
import ctypes
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, 'm53/rf-study')
from pack import pack

if not __debug__:
    sys.exit('Assertions required')
tools, joint = map(Path, sys.argv[1:])
Path('scratch').mkdir(exist_ok=True)
d = Path(tempfile.mkdtemp(dir='scratch', prefix='target.'))


def read(*args):
    return subprocess.check_output(args, text=True)


def sections(elf):
    for line in read(tools/'llvm-readelf', '-SW', elf).splitlines():
        fields = line.partition(']')[2].split()
        if len(fields) == 10 and 'A' in fields[6]:
            yield fields[0], fields[1], *(int(x, 16) for x in fields[2:5])


source = joint/'full-lto/study.elf'
blob = source.read_bytes()
body = bytearray(20128)
for key, kind, addr, off, size in sections(source):
    if key == '.bss':
        assert (addr, size) == (0x1c06f40, 1656)
    if kind == 'PROGBITS' and addr >= 0x1c020a0:
        start = addr - 0x1c020a0
        assert start + size <= len(body)
        body[start:start+size] = blob[off:off+size]
assert hashlib.sha256(body).hexdigest() == 'd75d1ba92f7c9510e37a0eccfd72b3dc3c49a749301490952537dfc8b8215326'
stream = pack(bytes(body))
assert len(stream) == 17417

for name, src in [('start', 'm53/boot/startup.S'), ('target', 'm67/target.c')]:
    read(tools/'clang', '-target', 'pi32v2', '-mcpu=r3', '-Oz', '-ffreestanding',
         '-fno-builtin', '-fno-jump-tables', '-Wall', '-Werror', '-fstack-usage',
         '-c', src, '-o', d/(name+'.o'))
elf = d/'study.elf'
read(tools/'ld.lld', '--gc-sections', '-T', 'm67/target.ld', d/'start.o', d/'target.o', '-o', elf)
assert not read(tools/'llvm-nm', '-u', elf).strip()
asm = read(tools/'llvm-objdump', '-d', elf)
assert 'elf32-pi32v2' in asm and '<unknown>' not in asm
(d/'asm').write_text(asm)
sizes = {k: size for k, _, _, _, size in sections(elf)}
assert set(sizes) == {'.entry', '.identity', '.normal', '.text', '.bss'}
frames = 0
for line in (d/'target.su').read_text().splitlines():
    _, size, mode = line.split('\t')
    assert mode == 'static'
    frames += int(size)
prefix = 160 + sizes['.text'] + sizes['.bss']
packed = prefix + len(stream)
print(d, sizes, 'frames', frames, 'prefix', prefix, 'delta', prefix-424,
      'packed', packed, 'slot margin', 16112-packed)

read('clang', '-DHOST', '-O2', '-shared', 'm67/target.c', '-o', d/'test.so')
expand = ctypes.CDLL(str(d/'test.so')).expand
expand.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]
arena = 0x9200 - 0x20a0
guard = bytes([0xa5])*32


def trial(data, span=arena, ok=False):
    initial = bytes(span-len(data)) + data
    ram = bytearray(guard + initial + guard)
    buf = (ctypes.c_ubyte * span).from_buffer(ram, len(guard))
    assert expand(buf, span, len(data)) == ok
    assert ram[:32] == ram[-32:] == guard
    result = ram[32:-32]
    assert result[len(body):] == initial[len(body):]
    if ok:
        assert result[:len(body)] == body
    return result


trial(stream, ok=True)
for n in range(len(stream)):
    assert not expand(None, arena, n)
for i in [*range(6), 7, len(stream)//2, len(stream)-1]:
    bad = bytearray(stream)
    bad[i] ^= 1
    trial(bad)
# Repair the wire CRC to exercise parser checks independently.
def repair(data):
    crc = binascii.crc_hqx(data[:-2], 0)
    for x in range(65536):
        tail = x.to_bytes(2, 'big')
        if binascii.crc_hqx(tail, crc) == 0x8fbc:
            return data[:-2]+tail
    raise AssertionError


trial(repair(stream[:6]+bytes([128])+stream[7:]))
# One literal then distance-one runs. Stop before the first colliding run.
bad = bytearray(stream)
bad[6:8] = b'\0A'
bad[8:208] = b'\xff\0'*100
pos, out = arena-len(bad)+8, 1
while out+128 <= pos+2:
    pos += 2
    out += 128
bad = repair(bad)
result = trial(bad)
assert result[:out] == b'A'*out and result[out:] == bad[out-(arena-len(bad)):]
print('host checks passed')
