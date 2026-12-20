"""Offline PI32v2 links. Run from fm1-ram-portal after M66, see README."""
import binascii
import hashlib
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

sys.path.insert(0, 'ble-boot/m67-expand')
from decode import decode, pack
from phase import Phase, dma_window

if not __debug__:
    sys.exit('Assertions required')

BASE = 0x1c02000
LIMIT = 0x7200
ROOTS = ['bridge_start', 'bridge_step', 'bridge_stop']


def edit(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def driver(folder, tools, obj, connected):
    # Reuse M61 ELF, map and direct call audits. RF bitcode folds into
    # the LTO object, so apply M66's input and calibration checks.
    src = Path('ble-boot/m61-joint/link/joint.py').read_text().split('for bus in (False, True):')[0]
    src = src.replace("src/'full.c'", "Path('ble-boot/m71-play/full.c')" if connected else "Path('ble-boot/m68-peripheral/link/full.c')")
    if connected:
        src = edit(src, "required = {'step'", "required = {*args.root, 'step'")
        src = src.replace("edges['play_entry']", "edges['original_play']")
    if obj.stem in ('inline', 'boundary'):
        src = edit(src, '        if full:\n            expected.add(str(args.rf_object))', '')
        helpers = "'patch_d', 'window', 'attenuation', 'sweep', 'detector', 'corrected', 'loopback', 'mode'"
        src = edit(src, "'run', 'm61_rf'", "'run', " + helpers)
        if obj.stem == 'inline':
            src = edit(src, "'m61_rf', 'rapp_low'", "'rapp_low'")
    path = folder/'joint.py'
    path.write_text(src)
    sys.argv = [str(path), str(tools), 'ble-boot/m53-boot/staging', str(obj.parent), '--rf-object', str(obj)]
    for root in ROOTS:
        sys.argv.extend(['--root', root])
    return runpy.run_path(str(path))


def link(folder, tools, obj, connected=True, lto=True):
    j = driver(folder, tools, obj, connected)
    sources = j['common'] + [Path('ble-boot/m71-play/full.c' if connected else 'ble-boot/m68-peripheral/link/full.c')]
    sources += j['protocol'] + list(map(Path, ['ble-boot/m61-joint/io/io.c', 'ble-boot/m68-peripheral/ll/ll.c', 'ble-boot/m68-peripheral/radio/radio.c']))
    roots = ['m61_spi', 'm61_poll', 'm61_dma', *ROOTS]
    label = 'full-lto' if lto else 'full-mock'
    raw, bss = j['link'](label, sources, ['--undefined='+r for r in roots], lto=lto)
    stream = pack(raw[160:])
    j['check_stream'](raw[160:], stream)
    if not connected:
        prefix, pad = j['link']('full-lto-prefix', [j['startup'], Path('ble-boot/m61-joint/link/prefix.c'),
                                Path('ble-boot/m53-boot/rf-study/unpack.c')],
                                ['--defsym=output=0x1c020a0', '--defsym=output_end='+hex(BASE+len(raw))])
        assert (len(raw), bss, len(stream), len(prefix)+pad) == (22260, 1836, 19343, 424)
        print('M68', len(raw), bss, len(stream), len(prefix)+pad+len(stream), flush=True)
        return
    body, gap = decode(stream, len(raw)-160, LIMIT)
    assert body == raw[160:] and gap > 0
    print(obj.stem, len(raw), bss, len(stream), gap, flush=True)
    return raw, bss, stream, gap, j['out']/label


def prefix(tools, folder, raw, bss, stream):
    """Specialize M67 constants and run its host guards on this exact stream."""
    body = raw[160:]
    assert len(raw)+bss <= LIMIT
    crc = hex(binascii.crc_hqx(body, 0))
    wire = hex(binascii.crc_hqx(stream, 0))
    core, tail = Path('ble-boot/m67-expand/target.c').read_text().split('#ifndef HOST')
    assert 'void boot' in tail and core.count('0xd03f') == 2
    core = edit(core, 'BODY = 20128, STREAM = 17417', f'BODY = {len(body)}, STREAM = {len(stream)}')
    core = edit(core.replace('0xd03f', crc), '0x8fbc', wire)
    source = folder/'expand.c'
    source.write_text(core + f'#ifndef HOST\n#define STATE_BYTES {bss}\n'
                      + Path('ble-boot/m71-play/handoff.c').read_text() + '#endif\n')
    # Preserve the descriptor in r0 across expansion. Return to low startup
    # before branching, leaving no decoder return address on the stack.
    startup = folder/'start.S'
    first, _ = Path('ble-boot/m53-boot/boot/startup.S').read_text().split(' r1 = zero_begin')
    startup.write_text(first + ' call boot\n goto image_boot\n')
    addr, = re.findall(r'^([0-9a-f]+) <boot>:', (folder/'asm').read_text(), re.M)
    assert BASE+160 <= int(addr, 16) < BASE+len(raw)
    ld = folder/'decoder.ld'
    script = edit(Path('ble-boot/m67-expand/target.ld').read_text(), '*(.normal)', '*(.normal) . = 0x1c020a0;')
    ld.write_text(script + f'image_boot = 0x{addr};\n')

    # Retain M67 target ELF, stack and malformed input tests, replacing
    # only the pinned M61 fixture and its paths.
    template = Path('ble-boot/m67-expand/target.py').read_text()
    before, rest = template.split("source = joint/")
    runner = before + rest[rest.index('for name, src in'):]
    runner = edit(runner, 'tools, joint = map(Path, sys.argv[1:])', '')
    runner = edit(runner, 'ble-boot/m53-boot/boot/startup.S', str(startup))
    runner = edit(runner, 'ble-boot/m67-expand/target.ld', str(ld))
    runner = edit(runner.replace('ble-boot/m67-expand/target.c', str(source)), '0x8fbc', wire)
    path = folder/'target.py'
    path.write_text(runner)
    result = runpy.run_path(str(path), init_globals=dict(tools=tools, body=body, stream=stream))
    check = folder/'host'
    subprocess.run(['clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                    '-fsanitize=undefined,bounds', '-fno-sanitize-recover=all',
                    '-I.', '-I', folder, f'-DSTATE_BYTES={bss}', 'ble-boot/m71-play/check.c',
                    'ble-boot/m61-joint/io/io.c', '-o', check], check=True)
    subprocess.run([check], input=stream+body, timeout=30, check=True)
    asm = result['asm']
    branch = re.search(r'call .*<boot>\s*\n\s*([0-9a-f]+):.*goto (\d+) ', asm)
    assert branch and int(branch[1], 16) + 4 + int(branch[2]) == int(addr, 16)
    assert result['sizes']['.text'] + 4 <= 512
    # The low stub replaces the original startup. Account for zero-filled
    # holes and hash the actual expanded resident bytes.
    low = bytearray(160)
    elf = result['elf']
    for key, _, address, offset, size in result['sections'](elf):
        if key in ('.entry', '.identity', '.normal'):
            pos = address - BASE
            assert 0 <= pos <= len(low)-size
            low[pos:pos+size] = elf.read_bytes()[offset:offset+size]
    return result['packed'], result['frames'], hashlib.sha256(low+body).hexdigest()


def phases(raw, bss, stream):
    end = 0x2000 + raw
    live = end + bss
    high = ('decoder', 0x9200, 0x9400)
    start = ('startup', 0x2000, 0x20a0)
    image = ('raw', 0x2000, end)
    state = ('state', end, live)
    dma = dma_window(live, live)
    try:
        dma_window(live, high[2])
    except ValueError:
        pass
    else:
        raise AssertionError('pinned DMA accepted')
    layouts = [
        (start, ('stream', 0x9200-stream, 0x9200), high),
        (image, high), (image, state, high), (image, state), (image, state, dma),
    ]
    return [29696-Phase(str(i), layout).free() for i, layout in enumerate(layouts)]


def main(tools, rf, cross):
    assert rf != cross
    work = Path(tempfile.mkdtemp(dir='scratch', prefix='m71.'))
    link(work, tools, rf/'m61_rf.o', False)
    for name in ('both', 'shared', 'scaled', 'indexed', 'm61_rf', 'inline', 'boundary'):
        obj = (cross if name in ('inline', 'boundary') else rf)/(name+'.o')
        for lto in ((True,) if obj.parent == cross else (True, False)):
            raw, bss, stream, gap, folder = link(work, tools, obj, lto=lto)
            packed, frames, digest = prefix(tools, folder, raw, bss, stream)
            if name == 'both' and lto:
                assert digest == '799a0d2a2f5bd979c9cef3f42042793257fda51ea0a651577b59b70a3e1f69cb'
                assert (len(raw), bss, len(stream), gap, packed) == (22208, 1876, 19297, 6977, 19833)
                assert phases(len(raw), bss, len(stream)) == [19969, 22720, 24596, 24084, 25592]
            print('RESULT', name, folder.name, len(raw), bss, len(stream), gap, packed,
                  packed-16112, frames, phases(len(raw), bss, len(stream)), digest, flush=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
