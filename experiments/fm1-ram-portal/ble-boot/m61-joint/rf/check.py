"""From experiment root, pass Sleep3 base, LLVM bin and M48 wl_rf_common.a."""
import hashlib
import re
import runpy
import subprocess
import sys
from pathlib import Path

if not __debug__:
    raise RuntimeError("checks require assertions")
src = Path("ble-boot/m61-joint/rf")
archive = Path(sys.argv[3])
if hashlib.sha256(archive.read_bytes()).hexdigest() != (
        "09a0812bcbd36f3b8cc6c897db133bea9bdf8cea652ddbcfadacd94ec4240599"):
    raise ValueError("expected M48 archive")
m = runpy.run_path("ble-boot/m59-rf/study.py")
d, tools = m["d"], m["tools"]
member = subprocess.check_output([tools/"llvm-ar", "p", archive, "wf_cfr_init.c.o"])
ir = subprocess.check_output([tools/"clang", "-target", "pi32v2", "-x", "ir", "-",
                              "-S", "-emit-llvm", "-o", "-"], input=member).decode()
line = next(x for x in ir.splitlines() if x.startswith("@rapp_ram_data ="))
words = list(map(int, re.findall(r"i32 (\d+)", line)))
assert len(words) == 128 and all(256 <= w <= 511 for w in words)
(d/"rapp_data.h").write_text("// Local low bytes from M48 SDK, see README\n"
    "static const B rapp_low[]={" + ",".join(str(w-256) for w in words) + "};\n")

# Independent register script transcribed from the SDK helpers. Each triple
# is entry, preserve mask (-1 saves a read), OR value. Two saved reads
# can be outstanding, unlike a stream of adjacent read-modify-writes.
ops = []
def read(e):
    ops.append((e, -1, 0))

def write(e, value, keep=0):
    ops.append((e, keep, value))

def update(e, keep, value):
    read(e)
    write(e, value, keep)

update(81, 252, 0)
for i, w in enumerate(words):
    update(92, 239, 16)
    update(93, 128, i)
    read(92)
    write(94, w % 256)
    write(92, (w >> 3) & 32, 223)
    update(92, 239, 0)
for e, keep, power_keep, power_bits in [(89,248,243,12), (90,199,207,48)]:
    read(88)
    write(e, 160)
    write(88, 0, keep)
    read(81)
    write(82 if e == 89 else 84, 100)
    write(83 if e == 89 else 85, 45)
    write(81, power_bits, power_keep)
read(88)
read(92)
write(91, 144)
write(88, 64, 63)
write(92, 0, 254)
read(81)
write(86, 214)
write(87, 63)
write(81, 128, 63)
update(81, 252, 2)
assert len(ops)*3 == 3537 and sum(k < 0 for _, k, _ in ops) == 521
group = None
reads, gaps = [], []
for pc, p in m["records"](m["data"]):
    if p[0] == 144:
        group = p[1]
    if 132 <= p[0] <= 135:
        reads.append((group, p[0], p[1]))
    if p[0] == 143:
        gaps.append((group, pc, int.from_bytes(p[1:], "little")))
assert gaps == [(10, 4639, 3537)]
assert reads == [(10, 134, e) for e in [97]*4+[98]*2+
                 [x for i in range(4,10) for x in (i,97 if i<8 else 98)]]

(d/"script.h").write_text("""
static void rapp(void) {
    static const int ops[][3]={
""" + ",\n".join("{%d,%d,%d}" % op for op in ops) + """
    };
    U saved[256]={0};
    for(U i=0;i<sizeof ops/sizeof ops[0] && !failed;i++) {
        const int *p=ops[i];
        if(p[1]<0) saved[p[0]]=window(2,p[0],-1);
        else window(2,p[0],(saved[p[0]]&p[1])|p[2]);
    }
}
""")

def replace(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)

radio = Path("ble-boot/m59-rf/radio.c").read_text()
radio = replace(radio, '#include "cal.h"', '''#include "cal.h"
#ifdef REFERENCE
#include "script.h"
#else
#include "rapp.h"
#endif''')
radio = replace(radio, 'p+=2; // omitted readback loop', '{ rapp(); p+=2; }')
radio = replace(radio, 'int radio(', 'int m61_rf(')
(d/"radio.c").write_text(radio.split("int entry(")[0])
flags = ["-Dprobe=m61_rf_unused_probe", "-I", src, "-I", "ble-boot/m59-rf"]
test = Path("ble-boot/m59-rf/test.c").read_text().replace("radio(", "m61_rf(")
test = replace(test, "static U reg", "static U stalls; static U reg")
test = replace(test, "if(a==BBP && fault==4) bus.reply=1<<17;", """
        if(a==BBP && fault==4) bus.reply=1<<17;
        if(a==BBP && fault==11 && win[2][93]==127 && rounds==2722) {
            stalls++;
            bus.reply=1<<17;
        }""")
test = replace(test, "assert(quiet==1", """
        if(fault==11) assert(stalls==32 && spi==0 && (win[2][92]&16));
        assert(quiet==1""")
test = replace(test, "fault<=10", "fault<=11")
(d/"unit.c").write_text(test)
def trace(name, *opts):
    return subprocess.check_output([m["host"](name, d/"unit.c", *flags, *opts)])

actual = trace("new")
assert actual == trace("script", "-DREFERENCE")
print("M61 matched requests", len(actual)//16, hashlib.sha256(actual).hexdigest())
build = m["build"]
build.__globals__["src"] = d
build("m61_rf", "m61_rf", 0x1c02000, *flags)
raw = build("expanded", "m61_rf", 0x1c05000, *flags)
stream = d/"expanded.lz"
stream.write_bytes(m["pack"](raw.read_bytes()))
subprocess.check_call([m["check"], stream, raw])
print("M61 packed", len(stream.read_bytes()) + len(m["decoder"].read_bytes()), d/"m61_rf.o")
