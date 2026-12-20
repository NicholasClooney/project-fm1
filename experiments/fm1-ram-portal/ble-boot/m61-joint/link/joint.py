"""Offline ELF accounting only. No loadable flat output."""
import argparse
import ctypes
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, 'ble-boot/m53-boot/rf-study')
from measure import pack

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('tools', type=Path)
parser.add_argument('staging', type=Path)
parser.add_argument('tables', type=Path)
parser.add_argument('--source', action='append', type=Path, default=[])
parser.add_argument('--root', action='append', default=[])
parser.add_argument('--rf-object', type=Path)
args = parser.parse_args()
if not __debug__:
    sys.exit('Assertions required')
assert hashlib.sha256((args.tables/'tables.h').read_bytes()).hexdigest() == (
    '7becf90a4dabd4faaa95892b1f4f7f0e17a70d3d8d584d512e02c70c7c799e3e')
for file, digest in (
    ('stage.c', '1aaad361a6db0d5a9b071b3ca147535b5b27699b64a17efa738074c806d82480'),
    ('sha256.inc', 'd320639e9e331e59f37d6e5ae8cdaa8f998955031ecbeeea9bc5d82665c8a06c'),
):
    assert hashlib.sha256((args.staging/file).read_bytes()).hexdigest() == digest
src = Path('ble-boot/m61-joint/link')
boot = Path('ble-boot/m53-boot/boot')
Path('scratch').mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='m61.', dir='scratch'))
print(out, flush=True)
BASE = 0x1c02000
LIMIT = 16112


def audit_calls(asm, full, lto):
    edges = {}
    for line in asm.decode().splitlines():
        label = re.match(r'^[0-9a-f]+ <([^>]+)>:$', line)
        if label:
            current = edges.setdefault(label[1], set())
        target = re.search(r'\b(?:call|goto) -?\d+ <([^>+]+)>', line)
        if target:
            current.add(target[1])
    assert 'boot' in edges['normal']
    if not lto:
        assert {'local', 'fallback', 'play_entry'} <= edges['boot']
        assert 'run' in edges['play_entry']
        if full:
            assert {'m61_rf', 'm61_shutdown'} <= edges['play_entry']
            assert 'run' in edges['m61_shutdown']
        else:
            assert 'rf_entry' in edges['play_entry']
    pending = ['normal']
    seen = set()
    while pending:
        caller = pending.pop()
        seen.add(caller)
        pending.extend(edges.get(caller, set()) - seen)
    required = {'step', 'sha256_transform'}
    if full:
        required.update(('run', 'm61_rf'))
    assert required <= seen, required - seen


def link(name, sources, roots=(), flags=(), lto=False):
    d = out/name
    d.mkdir()
    full = name.startswith('full-') and not name.endswith('-prefix')
    objects = []
    for i, source in enumerate(sources):
        obj = d/f'{i}-{source.stem}.o'
        options = []
        if source.suffix == '.c':
            options.append('-fstack-usage')
            if source.name == 'unpack.c':
                options.append('-fno-jump-tables')
            else:
                options.extend(['-ffunction-sections', '-fdata-sections'])
            if lto:
                options.extend(['-flto', '-fno-jump-tables'])
        if source.name == 'radio.c':
            options.extend(['-fno-jump-tables', '-Dentry=rf_entry', '-I', args.tables, *flags])
        if source == Path('ble-boot/m61-joint/io/io.c'):
            options.append('-fno-jump-tables')
        if source == src/'full.c':
            options.extend(['-I', args.staging.parents[1]])
        if source == src/'play.c':
            options.extend(['-I', args.staging])
        subprocess.check_call([args.tools/'clang', '-target', 'pi32v2', '-mcpu=r3',
                               '-Oz', '-ffreestanding', '-fno-builtin', '-Wall', '-Werror',
                               '-MD', *options, '-c', source, '-o', obj])
        objects.append(obj)
    if full:
        objects.append(args.rf_object)
    elf = d/'study.elf'
    subprocess.check_call([args.tools/'ld.lld', '--gc-sections', '-T', src/'joint.ld',
                           '-Map='+str(d/'link.map'), *roots, *objects, '-o', elf])
    layout = (d/'link.map').read_text()
    inputs = set(re.findall(r'(\S+\.o):\(', layout))
    if lto:
        expected = {str(objects[0]), str(elf)+'.lto.o'}
        if full:
            expected.add(str(args.rf_object))
        assert inputs == expected, inputs
    else:
        assert inputs == set(map(str, objects)), inputs
    asm = subprocess.check_output([args.tools/'llvm-objdump', '-d', elf])
    (d/'asm').write_bytes(asm)
    assert b'elf32-pi32v2' in asm and b'<unknown>' not in asm
    sections = subprocess.check_output([args.tools/'llvm-readelf', '-SW', elf], text=True)
    blob = elf.read_bytes()
    image = bytearray()
    bss = payload = 0
    for line in sections.splitlines():
        fields = line.partition(']')[2].split()
        if len(fields) != 10 or 'A' not in fields[6]:
            continue
        key, kind = fields[:2]
        address, offset, size = (int(x, 16) for x in fields[2:5])
        assert re.search(rf'^\s*{address:x}\s+{address:x}\s+{size:x}\s+\d+ {re.escape(key)}$', layout, re.M)
        if key == '.payload':
            assert kind == 'NOBITS' and address == 0x1c30000
            payload = size
        elif key == '.bss':
            assert kind == 'NOBITS' and address == BASE+len(image)
            bss = size
        else:
            assert key in ('.entry', '.identity', '.normal', '.text', '.rodata', '.data')
            assert kind == 'PROGBITS' and address >= BASE+len(image)
            image.extend(bytes(address-BASE-len(image)))
            image.extend(blob[offset:offset+size])
    assert bss and BASE+len(image)+bss <= 0x1c09400
    print(name, 'raw', len(image), 'BSS', bss, 'stage', payload, flush=True)
    assert not subprocess.check_output([args.tools/'llvm-nm', '-u', elf]).strip()
    assert re.search(r'^\s*1c020a0\s+1c020a0\s+\w+\s+\d+ \.text$', layout, re.M)
    if not lto:
        reports = list(d.glob('*.su'))
        if full:
            reports.append(args.rf_object.with_suffix('.su'))
        frames = [row.split('\t') for path in reports for row in path.read_text().splitlines()]
        assert frames and all(kind == 'static' for _, _, kind in frames)
        total = sum(int(n) for _, n, _ in frames)
        print('frame sum', total)
        assert total <= 4096
    if not name.endswith('-prefix'):
        assert payload == 90112
        for symbol in ('boot', 'ble_rf_fields', 'ble_rf_addr', 'ble_rf_agc', 'program', 'vga', 'sha256_transform', 'valid.pin', 'calls', 'bus', 'image', 'crc'):
            assert re.search(rf'\b{symbol}\b', layout), symbol
        rf = 'm61_rf' if full else 'rf_entry'
        if full:
            for sym in ('m61_rf', 'rapp_low', 'm61_spi', 'm61_poll', 'm61_dma'):
                assert re.search(rf' {sym}$', layout, re.M), sym
            assert 'm61_rf_unused_probe' not in layout
        if not lto:
            for sym in ('local', 'fallback', 'run', 'step', 'play_entry', rf):
                assert f'<{sym}>' in asm.decode(), sym
        if name.startswith('bus-'):
            for sym in ('channels', 'ram'):
                assert re.search(rf' {sym}$', layout, re.M)
        if not name.endswith('-roots'):
            for sym in ['mock', *args.root]:
                assert re.search(rf' {re.escape(sym)}$', layout, re.M), sym
            audit_calls(asm, full, lto)
    return bytes(image), bss


startup = boot/'startup.S'
subprocess.check_call(['clang', '-O2', '-shared', 'ble-boot/m53-boot/rf-study/unpack.c', '-o', out/'decoder.so'])
unpack = ctypes.CDLL(str(out/'decoder.so')).unpack
unpack.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]


def check_stream(body, stream):
    dst = ctypes.create_string_buffer(len(body))
    n = len(stream)
    assert unpack(stream, n, dst, len(body)) and dst.raw == body
    assert not unpack(stream, n, dst, len(body)-1)
    for i in range(n):
        assert not unpack(stream, i, dst, len(body))
    for pos in (0, 2, 4, 7):
        bad = bytearray(stream)
        bad[pos] ^= 1
        assert not unpack(bytes(bad), n, dst, len(body))
    assert not unpack(stream[:6]+bytes([128])+stream[7:], n, dst, len(body))


common = [startup, boot/'board.c', boot/'boot.c', boot/'nor.c']
protocol = [Path('ble-boot/m53-boot/protocol')/f'{s}.c' for s in ('probe', 'link', 'runtime')]
radio = Path('ble-boot/m59-rf/radio.c')

def compare(label, sources, roots, flags):
    for lto in (False, True):
        name = label+('-lto' if lto else '-mock')
        raw, bss = link(name, sources+args.source,
                        ['--undefined='+s for s in roots+args.root], flags, lto)
        body = raw[160:]
        stream = pack(body)
        check_stream(body, stream)
        prefix, pad = link(name+'-prefix', [startup, src/'prefix.c', Path('ble-boot/m53-boot/rf-study/unpack.c')],
                           ['--defsym=output=0x1c020a0', '--defsym=output_end='+hex(BASE+len(raw))])
        packed = len(prefix)+pad+len(stream)
        print('raw over', len(raw)-LIMIT, 'stream', len(stream), 'packed', packed, 'over', packed-LIMIT,
              'private deficit', packed+len(body)+bss-0x7400, flush=True)


for bus in (False, True):
    label = 'bus' if bus else 'compact'
    flags = ['-DCOMBINED'] if bus else []
    link(label+'-roots', sorted(common+[boot/'play.c']+protocol+[args.staging/'stage.c', radio], key=lambda f: f.stem),
         ['-u', 'run', '-u', 'rf_entry'], flags)
    compare(label, common+[src/'play.c']+protocol+[radio], [], flags)

if args.rf_object:
    subprocess.check_call(['clang', '-O2', '-Wall', '-Wextra', '-Werror',
                           '-fsanitize=undefined,bounds', '-fno-sanitize-recover=all',
                           '-I', args.staging.parents[1], src/'check.c', protocol[1],
                           protocol[0], '-o', out/'check'])
    subprocess.check_call([out/'check'])
    compare('full', common+[src/'full.c']+protocol+[Path('ble-boot/m61-joint/io/io.c')],
            ['m61_spi', 'm61_poll', 'm61_dma'], [])
