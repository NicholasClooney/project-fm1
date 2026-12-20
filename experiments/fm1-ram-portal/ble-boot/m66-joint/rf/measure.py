"""Offline only. Run from experiment root."""
import os
import re
import subprocess
from pathlib import Path
import runpy
import sys

sys.dont_write_bytecode = True
root = Path.home() / "Source/Projects/project-fm1/scratch"
sub = "experiments/fm1-ram-portal/scratch"
tools = Path(os.getenv("TOOLCHAIN", root/"m37-design"/sub/"m37-sizing-tools/llvm/bin"))
base = Path(os.getenv("SLEEP3", root/"tidepool-zip/tp/base"))
archive = Path(os.getenv("M48", root/"m48-worker"/sub/"wl_rf_common.a"))
sys.argv = ["check.py", str(base), str(tools), str(archive)]
rf = runpy.run_path("ble-boot/m61-joint/rf/check.py")
d = rf["d"]
sys.argv = ["joint.py", str(tools), "ble-boot/m53-boot/staging", str(d), "--rf-object", str(d/"m61_rf.o")]
joint = runpy.run_path("ble-boot/m61-joint/link/joint.py")

from rf_trace import records, word


def indexed(data, compact):
    """Rewrite compact register operands and relocate the replay interval."""
    pool = {}
    offsets = {}
    result = bytearray()
    cursor = skip = 0
    for pc, raw in records(data):
        if pc < skip:
            continue
        offsets[pc] = len(result)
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
        if op < 128:
            assert item == raw
            index = pool.setdefault(raw[1:], len(pool))
            item = bytes([op, index])
            assert list(pool)[index] == raw[1:]
        elif op == 0x8e:
            start = word(raw[1:3])
            end = start + word(raw[3:])
            item = bytes([op]) + offsets[start].to_bytes(2, "little") + (
                offsets[end]-offsets[start]).to_bytes(2, "little")
        result.extend(item)
    assert cursor == len(compact) and len(pool) == 230
    return ("static const U values[] = {" + ",".join(str(word(v))+"u" for v in pool)
            + "};\nstatic const B program[] = {" + ",".join(map(str, result)) + "};")


m = rf["m"]
replace = rf["replace"]
tables = (d/"tables.h").read_text()
old = "static const B program[] = {" + ",".join(map(str, m["compact"])) + "};"
(d/"indexed.h").write_text(replace(tables, old, indexed(m["data"], m["compact"])))
radio = (d/"radio.c").read_text()
bus = Path("ble-boot/m53-boot/rf-study/bus.c").read_text()
radio = replace(radio, '#include "../m53-boot/rf-study/bus.c"', '#include "bus.c"')
original = radio
match = re.search(r"static const uint32_t ble_rf_addr\[43\] = \{([^}]+)\};", tables)
addresses = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]+", match[1])]
assert len(addresses) == 43 and all(x < 1 << 18 and x % 4 == 0 for x in addresses)
scaled = "static const H ble_rf_addr[] = {" + ",".join(str(x//4) for x in addresses) + "};"
(d/"scaled.h").write_text(replace(tables, match[0], scaled))
address = replace(original, '#include "tables.h"', '#include "scaled.h"')
address = replace(address, "ble_rf_addr[op]", "(4u*ble_rf_addr[op])")
radio = replace(radio, '#include "tables.h"', '#include "indexed.h"')
radio = replace(radio, "reg?word(p)", "reg?values[*p]")
radio = replace(radio, "put(a,v); p+=4;", "put(a,v); p++;")
shared = ["request", "get", "put", "field", "pause_us"]
for name, variant, helpers in [
    ("indexed", radio, []), ("shared", original, shared),
    ("scaled", address, []), ("both", address, shared),
]:
    (d/"radio.c").write_text(variant)
    source = bus
    for helper in helpers:
        kind = "U" if helper in ("request", "get") else "void"
        token = f"static {kind} {helper}("
        source = replace(source, token, "__attribute__((noinline)) "+token)
    (d/"bus.c").write_text(source)
    assert rf["trace"](name) == rf["actual"]
    print(name, "matched", len(rf["actual"])//16, flush=True)
    rf["build"](name, "m61_rf", 0x1c02000, *rf["flags"])
    joint["args"].rf_object = d/(name+".o")
    joint["compare"]("full-"+name, joint["common"]+[Path("ble-boot/m61-joint/link/full.c")]
                     + joint["protocol"]+[Path("ble-boot/m61-joint/io/io.c")],
                     ["m61_spi", "m61_poll", "m61_dma"], [])

subprocess.check_call(["sh", "ble-boot/m61-joint/io/test.sh"])
subprocess.check_call(["sh", "ble-boot/m61-joint/shutdown/test.sh", "."])
subprocess.check_call(["sh", "ble-boot/m53-boot/staging/test.sh"], env=dict(os.environ, TOOLCHAIN=str(tools)))
