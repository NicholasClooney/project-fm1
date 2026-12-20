"""Offline ELF32, startup and in-memory BANKCB gates. Run without -O."""
from binascii import crc_hqx
from hashlib import sha256
import os
from pathlib import Path
import re
from struct import pack, unpack_from
import subprocess

if not __debug__:
    raise RuntimeError("assertions required")
d = Path("scratch/m53/boot")
tools = Path(os.environ["TOOLCHAIN"])
base = 0x1c02000
raw = (d / "raw").read_bytes()
elf = (d / "a.elf").read_bytes()
mapping = (d / "link.map").read_text()
asm = (d / "asm").read_text()
objects = {"startup", "board", "nor", "play", "boot"}


def wrap(data):
    assert 0 < len(data) <= 16112
    h = pack("<HHIIH", 1, len(data), base, 16, crc_hqx(data, 0))
    return h + pack("<H", crc_hqx(h, 0)) + data


def verify(bank):
    assert 16 < len(bank) <= 16128 and 160 + len(bank) <= 0x3fa0
    assert unpack_from("<HHII", bank) == (1, len(bank)-16, base, 16)
    assert unpack_from("<HH", bank, 12) == (crc_hqx(bank[16:], 0), crc_hqx(bank[:14], 0))


def layout(start, end):
    assert start == base + len(raw) and start % 4 == end % 4 == 0
    assert start < end <= base + 29696


def inspect(data, flat, link):
    assert data[:6] == b"\x7fELF\x01\x01"
    entry, ph, sh = unpack_from("<III", data, 24)
    assert entry == base
    ps, pn, ss, sn, st = unpack_from("<5H", data, 42)
    sections = [unpack_from("<10I", data, sh+i*ss) for i in range(sn)]
    names = sections[st][4]
    segments = [unpack_from("<8I", data, ph+i*ps) for i in range(pn)]
    expected = [".entry", ".identity", ".text", ".rodata", ".data", ".bss"]
    image = bytearray()
    for off, kind, flags, addr, pos, n, *_ in sections:
        if not flags & 2:
            continue
        name = data[names+off:].split(b"\0", 1)[0].decode()
        assert expected and expected.pop(0) == name
        assert re.search(rf"^ +{addr:x} +{addr:x} +{n:x} +\d+ {re.escape(name)}$", link, re.M)
        assert addr >= base+len(image)
        assert any(t == 1 and va == pa and va <= addr and
                   addr+n <= va+(ms if kind == 8 else fs) and
                   pos-o == addr-va for t,o,va,pa,fs,ms,*_ in segments)
        if name == ".bss":
            assert kind == 8 and len(image) == len(flat)
            layout(addr, addr+n)
            end = addr+n
        else:
            assert kind == 1 and pos+n <= len(data)
            image.extend(bytes(addr-base-len(image)))
            image.extend(data[pos:pos+n])
    assert not expected and image == flat
    assert image[64:112] == b"AC79BLIDfm1".ljust(16,b"\0")+b"portal-m53-A".ljust(32,b"\0")
    return end


def reject(fn, *args):
    try:
        fn(*args)
    except AssertionError:
        return
    raise ValueError(f"{fn.__name__} accepted damaged input")


end = inspect(elf, raw, mapping)
assert {Path(v).stem for v in re.findall(r"(\S+\.o):\(", mapping)} == objects
for obj in objects:
    deps = (d / (obj+".d")).read_text().split()[1:]
    assert deps == (["ble-boot/m53-boot/boot/startup.S"] if obj=="startup" else
                    [f"ble-boot/m53-boot/boot/{obj}.c", "ble-boot/m53-boot/boot/io.h"])
assert not subprocess.check_output([tools/"llvm-nm", "-u", d/"a.elf"])
assert not re.search(r"<__", asm)
assert re.search(r"call \d+ <play_entry>", asm)
assert len(re.findall(r"call r\d+", asm)) == 1
ops = [line.split("\t")[-1].strip() for line in asm.splitlines()
       if re.match(r" +[a-f0-9]+:", line)]
assert ops[:15] == ["r2 = 0","rete = r2",f"r1 = {base+112}","reti = r1","rti",
                    "cli",f"r1 = {0x1c09800}","ssp = r1",f"r1 = {0x1c0a800}",
                    "sp = r1",f"r1 = {base+len(raw)}",f"r2 = {end}","r3 = 0",
                    "[r1++=4] = r3","if (r1 != r2) goto -6 <normal+0x24>"]
assert ops[15].endswith("<boot>")
# Replay the matched store loop on poison and check every untouched byte.
ram = bytearray([165])*0x80000
ram[8192:8192+len(raw)] = raw
before = ram[:]
for i in range(8192+len(raw), end-0x1c00000, 4):
    ram[i:i+4] = bytes(4)
assert ram[:8192+len(raw)] == before[:8192+len(raw)]
assert ram[end-0x1c00000:] == before[end-0x1c00000:]
verify(wrap(raw))
verify(wrap(bytes(16112)))
reject(wrap, bytes(16113))
layout(base+len(raw), base+29696)
reject(layout, base+len(raw), base+29697)
reject(layout, base+len(raw), base+29700)
reject(layout, base+len(raw)-4, end)
reject(inspect, elf, raw[:-1], mapping)
reject(inspect, elf, raw, mapping.replace(".identity", ".lost"))
reject(inspect, elf.replace(b".rodata\0", b".orphan\0"), raw, mapping)
bank = wrap(raw)
reject(verify, bank[:-1])
for i in (14,16):
    bad = bytearray(bank)
    bad[i] ^= 1
    reject(verify, bad)
for name in ("clang","ld.lld","llvm-objcopy","llvm-objdump","llvm-readelf","llvm-nm"):
    print(name, sha256((tools/name).read_bytes()).hexdigest())
for name in ("a.elf","raw","link.map","asm"):
    print(name, sha256((d/name).read_bytes()).hexdigest())
usage = [line.split("\t") for obj in objects-{"startup"}
         for line in (d/(obj+".su")).read_text().splitlines()]
assert all(row[2]=="static" for row in usage)
total = sum(int(row[1]) for row in usage)
assert total < 4096
print("frames", total, "raw", len(raw), "room", 16112-len(raw),
      "wrapped",len(bank),"end",hex(160+len(bank)), "RAM", end-base)
