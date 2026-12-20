"""Recode a fresh M66 Both build. Run via run.sh from the experiment."""
from collections import Counter
from pathlib import Path
from textwrap import indent
import subprocess
import sys
import tempfile

sys.path[:0] = ['ble-boot/m71-play', 'ble-boot/sizing/radio', 'ble-boot/m53-boot/rf-study']
from measure import link, prefix, phases, edit
from rf_trace import program, records, encode, word


def recode(data, wide):
    compact = encode(data, {'ramp', 'span'})
    out = bytearray()
    offsets = {}
    stats = Counter()
    previous = None
    skip = cursor = 0
    for pc, raw in records(data):
        if pc < skip:
            continue
        offsets[pc] = len(out)
        op = compact[cursor]
        size = len(raw)
        if op == 0x92:
            size = 1
        elif 0x94 <= op <= 0x97:
            count = compact[cursor+2]
            size = 3 + count
            skip = pc + 3*count
        item = compact[cursor:cursor+size]
        cursor += size
        if op == 0x8e:
            start = word(raw[1:3])
            end = start + word(raw[3:])
            item = bytes([op]) + offsets[start].to_bytes(2, 'little') + (
                offsets[end]-offsets[start]).to_bytes(2, 'little')
        if op < 128:
            assert raw == item and op < 43
            if previous is not None and previous[0] == op:
                delta = word(previous[1:]) ^ word(raw[1:])
                shift = (delta & -delta).bit_length()-1
                if not delta:
                    item = bytes([43])
                elif delta == 1 << shift:
                    item = bytes([64+shift])
                elif wide and delta >> shift < 256:
                    item = bytes([96+shift, delta >> shift])
            stats[item[0]//32 if item[0] >= 64 else int(item[0] == 43)] += 1
        previous = raw
        out.extend(item)
    # Replays must begin on a self-contained instruction.
    for _, raw in records(data):
        if raw[0] == 0x8e:
            assert not 43 <= out[offsets[word(raw[1:3])]] < 128
    assert cursor == len(compact) == 4491 and sum(stats.values()) == 522
    print('literal/repeat/bit/mask', [stats[i] for i in range(4)], len(out), flush=True)
    return compact, out


def candidate(d, folder, data, wide):
    compact, out = recode(data, wide)
    def array(values):
        return 'static const B program[] = {' + ','.join(map(str, values)) + '};'
    tables = edit((d/'scaled.h').read_text(), array(compact), array(out))
    (folder/'coded.h').write_text(tables)
    src = edit((d/'radio.c').read_text(), '"scaled.h"', '"coded.h"')
    src = edit(src, 'U last=0', 'U index=0,base=0,last=0')
    decoder = Path('ble-boot/m74-rf-stream/decode.h').read_text()
    src = edit(src, 'U reg=op<128,a=reg?(4u*ble_rf_addr[op]):p[0];\n'
               '            U v=reg?word(p):rmw?last:p[1];', indent(decoder.rstrip(), ' '*12).lstrip())
    src = edit(src, "q=start;q<p;", "q=start;q<fields_end;")
    src = edit(src, 'put(a,v); p+=4;', 'put(a,v);')
    return '#define WIDE %d\n' % wide + src


def main(tools, chip, d):
    work = Path(tempfile.mkdtemp(dir='scratch', prefix='m74.'))
    data = program(chip/'ble_rf_tables_v15.h')
    expected = subprocess.check_output([d/'script'])
    assert len(expected) == 2704248*16
    flags = ['-I', d, '-I', 'ble-boot/m61-joint/rf', '-I', 'ble-boot/m59-rf', '-Dprobe=m61_rf_unused_probe']
    for name in ['both', 'bit', 'mask', 'shared', 'scaled', 'indexed', 'm61_rf']:
        obj = d/(name+'.o')
        if name in ('bit', 'mask'):
            folder = work/name
            folder.mkdir()
            src = folder/'radio.c'
            src.write_text(candidate(d, folder, data, name == 'mask'))
            unit = folder/'unit.c'
            unit.write_text((d/'unit.c').read_text())
            subprocess.check_call(['clang', '-O2', '-fsanitize=undefined,bounds',
                                   '-fno-sanitize-recover=all', *flags, unit, '-o', folder/'test'])
            actual = subprocess.check_output([folder/'test'])
            assert actual == expected, name
            print(name, 'matched', len(actual)//16, flush=True)
            subprocess.check_call([tools/'clang', '-target', 'pi32v2', '-mcpu=r3', '-Oz',
                '-fno-jump-tables', '-ffreestanding', '-fno-builtin', '-Wall', '-Werror',
                '-ffunction-sections', '-fdata-sections', *flags, '-c', src, '-o', obj])
        raw, bss, stream, gap, folder = link(work, tools, obj)
        packed, frames, digest = prefix(tools, folder, raw, bss, stream)
        if name == 'both':
            assert packed == 19833 and digest == '799a0d2a2f5bd979c9cef3f42042793257fda51ea0a651577b59b70a3e1f69cb'
        print('RESULT', name, len(raw), bss, len(stream), gap, packed, packed-16112,
              frames, phases(len(raw), bss, len(stream)), digest, flush=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
