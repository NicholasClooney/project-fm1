"""Offline WL82 leaf sizing on the M47 bare GATT build."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import measure
from rf_trace import transform

OUT = Path("scratch/m51-links")
BUILD = Path("scratch/B/build")
BOOT = BUILD / "fm1"
PLL = "set_pll_rn_en"
CCA = "confg_cca_for_trim"
ROOTS = [
    PLL, CCA, "get_wfa_pll_midbank", "get_wfa_pll_bank", "wfa_pll_bank_scan",
    "adc_pp_tune", "dem_filter_dc", "wf_rx_tune_test", "txiq_tune_soft",
    "rxdc_tune_soft", "quick_start_wifi_trim", "wf_rf_init",
    "wf_rf_common_init", "bt_reload_trim", "bt_rf_init",
]


def pin(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(path)


def add_log(tree):
    shim = tree / "ble/shim/misc.c"
    pin(shim, "ad30363b01a904fe6bbda8e349bd5bd76c44fd4593b6e269943533c09f8ffc04")
    src = shim.read_text()
    with (tree / "device/unity.c").open("a") as f:
        f.write("\n#include <stdarg.h>\n")
        f.write(src[src.index("static void fmt("):src.index("int printf(")])
        f.write("""
volatile char rf_log[96];
int printf(const char *format, ...) {
    char buf[sizeof rf_log];
    va_list args;
    va_start(args, format);
    fmt(buf, sizeof buf, format, args);
    va_end(args);
    unsigned n = 0;
    while ((rf_log[n] = buf[n]) != 0) ++n;
    return (int)n;
}
""")


def compile_case(base, tools, name, leaves):
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work = Path(tmp).resolve()
        tree = work / "input"
        shutil.copytree(base, tree, ignore=shutil.ignore_patterns(".git", ".toolchain", "__pycache__"))
        transform(tree, "ramp+slim+span+burst")
        header = tree / "bsp/chip/fm1_rf_cal.h"
        for leaf in leaves:
            local = "rn_en" if leaf == PLL else "cca_for_trim"
            measure.body(header, "fm1_rfc_" + local, f"    extern void {leaf}(void);\n    {leaf}();")
        if name == "logger":
            add_log(tree)
        obj = measure.compile_radio(work, tree, set("gatt log small bare".split()))
        target = OUT / (name + ".o")
        subprocess.run([tools / "llvm-objcopy", "--globalize-symbol=fm1_delay_us",
                        "--redefine-sym=fm1_delay_us=delay_us", *("--weaken-symbol=" + s for s in
                        ("memcpy", "memcmp", "memset")), obj, target], check=True)
        return target


def check_sections(sections):
    allocated = []
    for line in sections.splitlines():
        if re.match(r"^\s*\[\s*[1-9]\d*\]", line):
            fields = line.split("]", 1)[1].split()
            if "A" in fields[6]:
                allocated.append(fields[0])
    if allocated != [".text", ".bss"]:
        raise ValueError(allocated)


def link(tools, libs, obj, name, required, force=False):
    elf, log, layout, raw, pack = [OUT / (name + "." + ext) for ext in ("elf", "log", "map", "bin", "pack")]
    args = [tools / "ld.lld", "-mllvm", "-inline-minsize-hint-threshold=50", "--plugin-opt=O3",
            "--relax", "--gc-sections", "--error-limit=0", "--just-symbols=" + str(BOOT / "stage0.syms"),
            "-T", OUT / "study.ld", BOOT / "s1/mboot.o", BUILD / "rust/core.o",
            obj, "-o", elf, "-Map", layout]
    if force:
        args.append("-u" + required[0])
    result = subprocess.run(args + libs, capture_output=True, text=True)
    log.write_text(result.stderr)
    if result.returncode:
        missing = sorted(set(re.findall(r"undefined symbol: (\S+)", result.stderr)))
        if not force or not missing or any("undefined symbol:" not in line for line in
                                           result.stderr.splitlines() if "error:" in line):
            raise RuntimeError(result.stderr)
        print(name, len(missing), *missing, flush=True)
        return
    sections = subprocess.check_output([tools / "llvm-readelf", "-SW", elf], text=True)
    check_sections(sections)
    symbols = subprocess.check_output([tools / "llvm-nm", elf], text=True)
    for root in required:
        if not re.search(r" [Tt] " + root + "$", symbols, re.M):
            raise ValueError(root)
    end = int(re.search(r"^([0-9a-f]+) . __ram_end$", symbols, re.M)[1], 16)
    subprocess.run([tools / "llvm-objcopy", "-O", "binary", "-j", ".text", elf, raw], check=True)
    if name == "control":
        pin(raw, "220faf31f88061918371e0c43ed2c19e58c1bfe2258365d103aa84ed8d3ce3a5")
    subprocess.run([sys.executable, BUILD.parent / "tools/pack_stage1.py", raw, pack], check=True)
    subprocess.run(["scratch/m45/check", pack, raw], check=True)
    size = pack.stat().st_size
    total = size + (BOOT / "stage0.bin").stat().st_size
    if name == "control" and (size, total, end) != (17187, 19703, 0x1c0a1a8):
        raise ValueError("M47 baseline drift")
    print(name, raw.stat().st_size, size, total, total - 19703, total - 16112,
          size - 16172, hex(end), end - 0x1c09300, flush=True)


def run(base, sdk, logged=False):
    tools = Path(os.environ["TOOLCHAIN"]).resolve() / "bin"
    os.environ.update(FM1B_TOOLCHAIN="open", FM1B_OPEN_TC=str(tools), JIELI_TOOLCHAIN=str(tools.parent))
    libs = [sdk / "wl_rf_common.a", sdk / "btctrler.a"]
    pin(libs[0], "09a0812bcbd36f3b8cc6c897db133bea9bdf8cea652ddbcfadacd94ec4240599")
    pin(libs[1], "d98f2ad9d483cd2c103cab56c2760162edf92cc451a04e5668af02a590c95cb3")
    pin(base / "bsp/chip/fm1_rf_cal.h", "06a2507034ffa993b94e6b8b0174160ba4f9d85ba1b794f5cc4f9bbd8fb2abdc")
    OUT.mkdir(parents=True, exist_ok=True)
    ld = (BOOT / "stage1.ld").read_text()
    ld = ld.replace("*(.text ", "*(.ram_text* .rf.text* .text ").replace("*(.bss ", "*(.noinit* .pool* .bss ")
    (OUT / "study.ld").write_text(ld.replace("0x1c0a800", "0x1c30000").replace("__stage0_limit", "0x1c30000"))
    measure.prepare_decoder()
    if logged:
        logger = compile_case(base, tools, "logger", [])
        for root in ("get_wfa_pll_midbank", "wfa_pll_bank_scan", "quick_start_wifi_trim"):
            link(tools, libs, logger, "log-" + root, [root, "printf"], True)
        return
    control = compile_case(base, tools, "control", [])
    link(tools, libs, control, "control", [])
    for name, leaves in [("pll", [PLL]), ("cca", [CCA]), ("both", [PLL, CCA])]:
        link(tools, libs, compile_case(base, tools, name, leaves), name, leaves)
    for root in ROOTS:
        link(tools, libs, control, root, [root], True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("sdk", type=Path)
    parser.add_argument("--logged", action="store_true")
    run(**vars(parser.parse_args()))
