"""M48 dependency probes. No stubs for unresolved SDK symbols, no runnable images."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from measure import compile_radio, replace

tools = Path(os.environ["TOOLCHAIN"]).resolve() / "bin"
os.environ.update(FM1B_TOOLCHAIN="open", FM1B_OPEN_TC=str(tools), JIELI_TOOLCHAIN=str(tools.parent))
base, build, script, sdk, engine = map(Path, sys.argv[1:])
out = Path("scratch/m48")
out.mkdir(parents=True, exist_ok=True)
libs = [sdk / "wl_rf_common.a", sdk / "btctrler.a"]
for lib in [*libs, engine]:
    print(lib, hashlib.sha256(lib.read_bytes()).hexdigest())
    with (out / (lib.name + ".nm")).open("w") as f:
        subprocess.run([tools / "llvm-nm", "-A", "-g", "--defined-only", lib], stdout=f, check=True)

def weaken(unity, target):
    flags = ["--weaken-symbol=" + s for s in ("memcpy", "memset", "memcmp")]
    subprocess.run([tools / "llvm-objcopy", *flags, unity, target], check=True)


obj = out / "no-rf.o"
with tempfile.TemporaryDirectory(dir=out) as tmp:
    unity = compile_radio(Path(tmp).resolve(), base.resolve(), set("gatt log small bare rf".split()))
    weaken(unity, obj)

d = build / "fm1"
link = [tools / "ld.lld", "-mllvm", "-inline-minsize-hint-threshold=50", "--plugin-opt=O3",
        "--relax", "--gc-sections", "--error-limit=0", "--just-symbols=" + str(d / "stage0.syms"),
        "-T", script, d / "s1/mboot.o", build / "rust/core.o", obj]
for roots in ("", "wf_rf_common_init", "wf_rf_init", "quick_start_wifi_trim", "wfa_pll_bank_scan",
              "bt_rf_analog_init", "bt_reload_trim", "bt_rf_init", "wf_rf_init bt_rf_init",
              "connectivity_wl82_bluetooth_start"):
    name = roots.replace(" ", "+") or "control"
    archives = [engine] if roots.startswith("connectivity") else libs if roots else []
    result = subprocess.run([*link, "-o", out / (name + ".elf"), "-Map", out / (name + ".map"),
                             *("-u" + s for s in roots.split()), *archives], capture_output=True, text=True)
    (out / (name + ".log")).write_text(result.stderr)
    missing = sorted(set(re.findall(r"undefined symbol: (\S+)", result.stderr)))
    print(name, result.returncode, len(missing), *missing[:8])
    if not roots or not missing:
        result.check_returncode()

# Optimistic stored-187 proxy. No provisioning, validation or fallback.

with tempfile.TemporaryDirectory(dir=out) as tmp:
    work = Path(tmp).resolve()
    source = work / "stored"
    shutil.copytree(base, source, ignore=shutil.ignore_patterns(".git", ".toolchain", ".venv"))
    replace(source / "device/bt_own.c", "fm1_rf_cal_on = 1;", "fm1_rf_cal_on = 0;")
    unity = compile_radio(work, source, set("gatt log small bare".split()))
    weaken(unity, out / "stored.o")
    subprocess.run([*link[:-1], out / "stored.o", "-o", out / "stored.elf",
                    "-Map", out / "stored.map"], check=True)

for name in ("control", "stored", "gatt-log-small-bare", "with-strip"):
    raw = (out if name in ("control", "stored") else script.parent) / (name + ".bin")
    elf = raw.with_suffix(".elf")
    if raw.parent == out:
        subprocess.run([tools / "llvm-objcopy", "-O", "binary", "-j", ".text", elf, raw], check=True)
    pack = out / (name + ".pack")
    subprocess.run([sys.executable, build.parent / "tools/pack_stage1.py", raw, pack], check=True)
    subprocess.run([script.parent / "check", pack, raw], check=True)
    symbols = subprocess.check_output([tools / "llvm-nm", elf], text=True)
    end = int(re.search(r"^([0-9a-f]+) . __ram_end$", symbols, re.M).group(1), 16)
    size = pack.stat().st_size
    print(name, raw.stat().st_size, size, size + (d / "stage0.bin").stat().st_size,
          hex(end), end - 0x1c09300, size - 16172)
