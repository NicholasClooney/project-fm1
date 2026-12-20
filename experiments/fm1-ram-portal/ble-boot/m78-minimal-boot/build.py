#!/usr/bin/env python3
"""M78 minimal boot: the one build entry point. Offline; never loads or flashes.

  build.py size TOOLS RF_OBJECT TABLES_DIR   16 KiB boot-area link, packed size
  build.py ram  TOOLS                         RAM test image for m-flasher run-ram

TOOLS is the PI32v2 LLVM bin directory. Outputs go to scratch/m78 (gitignored).
`size` needs the local M59 RF object (see ../m59-rf/README.md); `ram` needs nothing
external. Run from the experiment folder (experiments/fm1-ram-portal).
"""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
BB = HERE.parent  # ble-boot
OUT = Path('scratch/m78')
SLOT = 16112
PREFIX = 532  # M73 estimate: boot 160 + decoder 368 + result 4
RAM_BASE = 0x01C30000
RAM_LIMIT = 0x01C7FD80

sys.path.insert(0, str(BB / 'm67-expand'))
sys.path.insert(0, str(HERE / 'host'))
FLAGS = ['-target', 'pi32v2', '-mcpu=r3', '-Oz', '-ffreestanding', '-fno-builtin', '-Wall', '-Werror']
LTO = ['-ffunction-sections', '-fdata-sections', '-flto', '-fno-jump-tables']


def run(*cmd):
    subprocess.check_call([str(c) for c in cmd])


def compile_all(tools, srcs, out, extra=lambda s: []):
    objs = []
    for i, s in enumerate(srcs):
        o = out / ('%d-%s.o' % (i, s.stem))
        opt = [] if s.suffix == '.S' else ['-I', BB / 'm53-boot' / 'boot'] + LTO
        run(Path(tools) / 'clang', *FLAGS, *opt, *extra(s), '-c', s, '-o', o)
        objs.append(o)
    return objs


def size(tools, rf, tables):
    from decode import pack
    out = OUT / 'size'
    out.mkdir(parents=True, exist_ok=True)
    srcs = [BB / 'm53-boot/boot/startup.S', BB / 'm53-boot/boot/board.c', BB / 'm53-boot/boot/boot.c',
            HERE / 'stage/nor.c', HERE / 'stage/size-full.c', HERE / 'stage/probe.c', HERE / 'stage/link-min.c',
            BB / 'm53-boot/protocol/runtime.c', BB / 'm61-joint/io/io.c',
            BB / 'm68-peripheral/ll/ll.c', BB / 'm68-peripheral/radio/radio.c']
    defs = os.environ.get('M78_DEFS', '').split()

    def extra(s):
        if s.name == 'radio.c':
            return ['-Dentry=rf_entry', '-I', tables]
        return defs

    objs = compile_all(tools, srcs, out, extra)
    elf = out / 'study.elf'
    roots = ['--undefined=' + r for r in ['m61_spi', 'm61_poll', 'm61_dma', 'bridge_start', 'bridge_step']]
    run(Path(tools) / 'ld.lld', '--gc-sections', '-T', BB / 'm61-joint/link/joint.ld', '-Map=' + str(out / 'link.map'),
        *roots, *objs, rf, '-o', elf)
    run(Path(tools) / 'llvm-objcopy', '-O', 'binary', *['--only-section=.' + n for n in
        ('entry', 'identity', 'normal', 'text', 'rodata', 'data')], elf, out / 'raw.bin')
    raw = (out / 'raw.bin').read_bytes()
    stream = len(pack(raw[160:]))
    packed = stream + PREFIX
    print('size-check raw %d stream %d packed %d (prefix est %d) slot %d -> %s %d B' % (
        len(raw), stream, packed, PREFIX, SLOT, 'room' if packed <= SLOT else 'OVER', abs(SLOT - packed)))
    return packed


def ram(tools):
    import send
    out = OUT / 'ram'
    out.mkdir(parents=True, exist_ok=True)
    payload = send.stub_payload()
    pin = ','.join('0x%02x' % b for b in hashlib.sha256(payload).digest())
    defs = ['-DRAM_TEST', '-DPAYLOAD_LENGTH=%d' % len(payload), '-DPAYLOAD_PIN=' + pin, '-DM78_DISCOVERY', '-DM78_NAME']
    srcs = [HERE / 'ram/start.S', HERE / 'ram/main.c', HERE / 'ram/screen.c', HERE / 'stage/link-min.c',
            HERE / 'stage/probe.c', BB / 'm53-boot/protocol/runtime.c']
    objs = compile_all(tools, srcs, out, lambda s: [] if s.suffix == '.S' else defs + ['-I', HERE / 'stage'])
    elf = out / 'ram.elf'
    run(Path(tools) / 'ld.lld', '--gc-sections', '-T', HERE / 'ram/ram.ld', '-Map=' + str(out / 'ram.map'), *objs, '-o', elf)
    img = out / 'm78-ram.bin'
    run(Path(tools) / 'llvm-objcopy', '-O', 'binary', elf, img)
    with open(out / 'ram.asm', 'w') as f:
        subprocess.check_call([str(Path(tools) / 'llvm-objdump'), '-d', str(elf)], stdout=f)
    data = img.read_bytes()
    print('ram image %s %d bytes at 0x%08X..0x%08X sha256 %s' % (img, len(data), RAM_BASE, RAM_BASE + len(data),
          hashlib.sha256(data).hexdigest()))
    print('payload sha256', hashlib.sha256(payload).hexdigest())
    return img


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == 'size':
        size(a[1], a[2], a[3])
    elif len(a) == 2 and a[0] == 'ram':
        ram(a[1])
    else:
        sys.exit(__doc__)
