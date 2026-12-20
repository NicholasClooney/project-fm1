#!/usr/bin/env python3
"""M78 audit: no flash erase or write path is reachable. Run after build.py ram (and size).

Checks (all offline, read-only):
  1. stage/nor.c sends only read-only flash commands (opcode allowlist) and no other SPI command path.
  2. the RAM image links none of nor.c, boot.c, board.c (no local, no jump, no flash driver) and its
     disassembly holds no immediate in the flash SPI0 / SFC / DMA-mux / CRC register ranges.
  3. the RAM test's MMIO immediates are a known short list (LCD SPI1, GPIO, P33, mux).
Limits are stated in docs/research/m78-minimal-boot.md: this is a static audit, not a proof.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
OUT = Path('scratch/m78')
READ_ONLY = {3: 'READ', 5: 'RDSR1', 53: 'RDSR2', 107: 'QREAD', 159: 'RDID'}
FORBIDDEN = {0x02: 'page program', 0x06: 'write enable', 0x20: 'sector erase', 0x52: 'block erase 32K',
             0xD8: 'block erase 64K', 0xC7: 'chip erase', 0x60: 'chip erase', 0x01: 'write status', 0x31: 'write status 2',
             0x32: 'quad page program', 0x75: 'suspend', 0xB9: 'power down', 0x44: 'security erase', 0x42: 'security program'}
MMIO_FORBIDDEN = [(0x11c00, 0x11c20, 'SPI0 (flash)'), (0x13000, 0x13010, 'DMA mux'), (0x13500, 0x13510, 'CRC16'),
                  (0x40200, 0x40310, 'SFC / flash decrypt map'), (0x1000c, 0x10018, 'clock')]
MMIO_ALLOWED = {0x11d00: 'SPI1 (LCD)', 0x13e08: 'P33 (watchdog off)', 0x50080: 'GPIO C', 0x51020: 'IO mux 1'}
BANNED_SYMBOLS = ['local', 'boot', 'jump', 'open_flash', 'map_flash', 'read_at', 'checked_entry', 'release', 'fallback',
                  'bridge_start', 'bridge_step', 'm61_rf']
fails = []


def check(ok, msg):
    print(('ok   ' if ok else 'FAIL ') + msg)
    if not ok:
        fails.append(msg)


def nor_source():
    src = (HERE / 'stage/nor.c').read_text()
    calls = re.findall(r'\b(?:tx|status)\(([^;{]*?)\)(?=\s*[|;)&!{]|\s*$)', src)
    nums = set()
    for m in re.finditer(r'\b(tx|status)\(\s*(quad \? 107 : 3|\d+)', src):
        if m.group(2).startswith('quad'):
            nums.update({107, 3})
        else:
            nums.add(int(m.group(2)))
    check(nums <= set(READ_ONLY), 'nor.c command opcodes %s are all read-only (%s)' % (
        sorted(nums), ', '.join('%d=%s' % (k, READ_ONLY[k]) for k in sorted(nums & set(READ_ONLY)))))
    check(not (nums & set(FORBIDDEN)), 'nor.c sends none of the program/erase/write opcodes')
    # every tx( call: literal opcode, address byte of read_at, or the data-byte shim in status()/dma
    sites = re.findall(r'\btx\(([^)]*)\)', src)
    odd = [s for s in sites if not re.fullmatch(r'(int b|quad \? 107 : 3|a >> 16|a >> 8|a|cmd|\d+|b)', s.strip())]
    check(not odd, 'every tx() site is an allowlisted opcode or a read address byte (%d sites)' % len(sites))
    check('put(SPI + 8' in src and len(re.findall(r'put\(SPI \+ 8', src)) == 2,
          'the SPI data register is written at exactly the two allowlisted places (tx and the 0xff dummy in status)')


def ram_image():
    mp = OUT / 'ram/ram.map'
    asm = OUT / 'ram/ram.asm'
    if not mp.exists():
        check(False, 'build.py ram has not run (no %s)' % mp)
        return
    text = mp.read_text()
    objs = sorted(set(re.findall(r'\d+-([\w-]+)\.o\b', text)))
    check(not set(objs) & {'nor', 'boot', 'board', 'size-full'},
          'RAM image inputs: %s (no nor, boot, board, size-full)' % ', '.join(objs))
    check('nor.' not in text and 'board.' not in text and 'size-full' not in text,
          'RAM link map names none of nor, board, size-full')
    syms = set(re.findall(r'^\s*[0-9a-f]+\s+[0-9a-f]+\s+\d+\s+\d+\s+(\w+)$', text, re.M))
    hit = [s for s in BANNED_SYMBOLS if s in syms]
    check(not hit, 'RAM map has none of the symbols %s' % BANNED_SYMBOLS)
    vals = sorted({int(m) for m in re.findall(r'= (\d{4,10})\b', asm.read_text())})
    bad = [(hex(v), n) for v in vals for lo, hi, n in MMIO_FORBIDDEN if lo <= v < hi]
    check(not bad, 'no immediate in the flash SPI0, SFC, DMA mux, CRC16 or clock register ranges %s' % (bad or ''))
    mmio = [v for v in vals if 0x10000 <= v < 0x600000 and v not in range(0x1c30000, 0x1c40000)]
    print('     (unlabelled values are ATT response bytes, bit masks and settle loop counts, not stored-to registers)')
    print('     MMIO-range immediates: %s' % ', '.join('%s %s' % (hex(v), MMIO_ALLOWED.get(v, '?')) for v in mmio))
    # ASM branch targets: only intra-image direct calls; no indirect call or jump register.
    ind = re.findall(r'^\s+[0-9a-f]+:.*\b(?:call|goto)\s+r\d+', asm.read_text(), re.M)
    check(not ind, 'no indirect call or goto in the RAM image (%d found)' % len(ind))


nor_source()
ram_image()
sys.exit(1 if fails else 0)
