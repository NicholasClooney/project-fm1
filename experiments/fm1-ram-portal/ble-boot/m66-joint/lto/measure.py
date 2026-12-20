"""Offline cross-RF LTO experiment. Run from the experiment root."""
import os
from pathlib import Path
import re
import subprocess
import sys

if not __debug__:
    sys.exit("Assertions required")

cache = Path.home() / "Source/Projects/project-fm1/scratch"
member = Path("experiments/fm1-ram-portal/scratch")
tools = Path(os.getenv("TOOLCHAIN", cache/"m37-design"/member/"m37-sizing-tools/llvm/bin"))
base = Path(os.getenv("SLEEP3_BASE", cache/"tidepool-zip/tp/base"))
archive = Path(os.getenv("M48_ARCHIVE", cache/"m48-worker"/member/"wl_rf_common.a"))


def run(script, *args):
    log = subprocess.check_output([sys.executable, "-B", script, *args], text=True)
    print(log, flush=True)
    return log


def tables(directory):
    """Compare retained RF bytes across links, independent of section order."""
    folder = directory/"full-lto"
    layout = (folder/"link.map").read_text()
    elf = folder/"study.elf"
    sections = subprocess.check_output([tools/"llvm-readelf", "-SW", elf], text=True)
    row = next(line for line in sections.splitlines() if " .rodata " in line)
    addr, offset, size = (int(x, 16) for x in row.partition("]")[2].split()[2:5])
    data = elf.read_bytes()[offset:offset+size]
    result = {}
    for key in ("program", "ble_rf_fields", "ble_rf_addr", "rapp_low", "vga", "ble_rf_agc"):
        line, = [s for s in layout.splitlines() if s.endswith(" "+key)]
        at, _, length, *_ = line.split()
        start = int(at, 16) - addr
        end = start + int(length, 16)
        assert 0 <= start < end <= len(data)
        result[key] = data[start:end]
    return result


def joint(driver, obj, raw, packed):
    log = run(driver, tools, "ble-boot/m53-boot/staging", obj.parent, "--rf-object", obj)
    assert f"full-lto raw {raw} BSS 1656 stage 90112\n" in log
    assert "full-lto-prefix raw 420 BSS 4 stage 0" in log
    assert f"packed {packed} over {packed-16112} " in log.splitlines()[-1]
    return tables(Path(re.search(r"^scratch/m61\.\S+", log, re.M)[0]))


rf = run("ble-boot/m61-joint/rf/check.py", base, tools, archive)
assert ("M61 matched requests 2704248 "
        "73c9845cd44c35c16cdf660c945963adc5b9270e1e28f8b28e7dfb8d63a166c3") in rf
obj = Path(rf.splitlines()[-1].split()[-1])
d = obj.parent
original = Path("ble-boot/m61-joint/link/joint.py")
reference = joint(original, obj, 20288, 17841)

# M61 is a top-level CLI. Adapt a private copy, keeping its link, prefix,
# disassembly, call graph, section, decoder and negative checks together.
def driver(inline):
    changes = [
        ("for bus in (False, True):", "for bus in ():"),
        ("for lto in (False, True):", "for lto in (True,):"),
        ("        if full:\n            expected.add(str(args.rf_object))", ""),
    ]
    # Inlining folds the RF entry into boot. Require its calibration and
    # shutdown helpers on the normal path even when the entry is retained.
    helpers = "'patch_d', 'window', 'attenuation', 'sweep', 'detector', 'corrected', 'loopback', 'mode'"
    changes.append(("'run', 'm61_rf'", ("'run', " if inline else "'run', 'm61_rf', ") + helpers))
    if inline:
        changes.append(("'m61_rf', 'rapp_low'", "'rapp_low'"))
    source = original.read_text()
    for old, new in changes:
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    path = d/"joint.py"
    path.write_text(source)
    return path


header = d/"boundary.h"
header.write_text("__attribute__((noinline)) int m61_rf(unsigned, const unsigned char *const []);\n")
for inline, raw, packed in [(True, 20428, 17982), (False, 20148, 17727)]:
    print("RF LTO, allow inlining:", inline, flush=True)
    bitcode = d/("inline.o" if inline else "boundary.o")
    subprocess.check_call([
        tools/"clang", "-target", "pi32v2", "-mcpu=r3", "-Oz", "-fno-jump-tables",
        "-ffreestanding", "-fno-builtin", "-Wall", "-Werror", "-ffunction-sections",
        "-fdata-sections", "-flto", "-I", d, "-Dprobe=m61_rf_unused_probe",
        "-Im61/rf", "-Im59/rf", *([] if inline else ["-include", header]),
        "-c", d/"radio.c", "-o", bitcode])
    assert joint(driver(inline), bitcode, raw, packed) == reference

subprocess.check_call(["sh", "ble-boot/m61-joint/io/test.sh"])
subprocess.check_call(["sh", "ble-boot/m61-joint/shutdown/test.sh", "."])
print("PASS offline comparisons. BLOCK storage and expansion.")
