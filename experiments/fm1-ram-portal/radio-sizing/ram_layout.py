"""M52 offline link and interval checks. Addresses below are RAM offsets."""
from itertools import combinations
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import measure


def relocate(ld):
    if ld.count(".bss (NOLOAD)") != 1 or ld.count("__ram_end <= __stage0_limit") != 1:
        raise ValueError("unexpected stage 1 linker script")
    return (ld.replace("0x1c0a800", "0x1c16800")
            .replace(".bss (NOLOAD)", ".bss 0x1c0a800 (NOLOAD)")
            .replace("__ram_end <= __stage0_limit",
                     "__payload_end <= __stage0_limit && __ram_end <= 0x1c16800"))


def build(obj, work):
    tools = Path(os.environ["TOOLCHAIN"]).resolve() / "bin"
    measure.prepare_decoder()
    boot = work / "boot"
    shutil.copytree("scratch/B", boot)
    measure.replace(boot / "rust/src/stage0.rs", "0x3f2c", "0x4500")
    measure.replace(boot / "tools/stage0.ld.S", "256", "128", 2)
    subprocess.run(["make", "build/fm1/stage1.ld", "build/fm1/stage0.syms"],
                   cwd=boot, check=True, stdout=subprocess.DEVNULL)
    for name in ("bare", "strip"):
        tree = boot if name == "bare" else measure.prepare_strip(work, boot)
        target = "gatt-m52-" + name
        s0, init, end, total = measure.measure(target, obj, tools, tree,
                                              encoder=os.environ["UPKR"], layout=relocate)
        print(name, s0, hex(init), hex(end), total, total - 16112, total - s0, flush=True)
        stage0 = (tree / "build/fm1/stage0.map").read_text()
        Path(f"scratch/m45/{target}.stage0.map").write_text(stage0)
        stage1 = Path(f"scratch/m45/{target}.map").read_text()
        for symbol, addr in {
            "stage1_entry": 0x2000 + s0, "__stage0_bss_start": 0x9380,
            "__stage0_bss_end": 0x93D0, "__exception_stack_bottom": 0x9400,
            "__exception_stack_top": 0x9800, "__main_stack_bottom": 0x9800,
            "__main_stack_top": 0xA800,
        }.items():
            verify(stage0, symbol, addr)
        for symbol, addr in {
            "boot_main": 0x2000 + s0, "__bss_start": 0xA800,
            "__bss_end": end - BASE, "bb": 0xA830, "bll": 0xAE28,
            "fm1_ble_pll_tbl": 0xB08C, "drv": 0xB5F0,
        }.items():
            verify(stage1, symbol, addr)
        for symbol in ("board_hold", "rom_download"):
            if not re.search(rf" {symbol}$", stage0, re.M):
                raise ValueError(symbol)
        args = (s0, init - BASE, end - BASE, total - s0)
        check(*args)
        try:
            check(*args, vectors=True)
        except ValueError as exc:
            if "retained overlaps rx" not in str(exc):
                raise
            print("BLOCK:", exc, "and event, flash overflow")
        else:
            raise ValueError("expected vector conflict")
        if total <= 16112:
            raise ValueError("unexpected flash fit, recheck baseline")


BASE = 0x1C00000


def verify(mapping, symbol, addr):
    if not re.search(rf"^\s*{BASE + addr:x}\s+.*\s{symbol}(?: = \.)?$", mapping, re.M):
        raise ValueError(f"map drift: {symbol}")


def disjoint(**ranges):
    for name, (start, stop) in ranges.items():
        if not 0 <= start < stop <= 0x80000:
            raise ValueError(name)
    for (a, (lo, hi)), (b, (left, right)) in combinations(ranges.items(), 2):
        if lo < right and left < hi:
            raise ValueError(f"{a} overlaps {b}")


def check(s0, init, end, packed, *, size=88 * 1024, dest=0x30000,
          bss=0xA800, probs=0xED00, vectors=False, early_clear=False,
          updater=False, stopped=True):
    entry = 0x2000 + s0
    fixed = dict(low=(0, 0x2000), stage0=(0x2000, entry), data=(0x9380, 0x9400),
                 exception=(0x9400, 0x9800), main=(0x9800, 0xA800),
                 dma_slot=(0x16800, 0x20000), loader1=(0x20000, 0x28000),
                 loader2=(0x28000, 0x30000), log=(0x7F000, 0x7FD80),
                 retained=(0x7FD80, 0x80000))
    pack = (0xA800, 0xA800 + packed)
    live = dict(stage1=(entry, init), bss=(bss, end))
    disjoint(**fixed, source=(entry, entry + packed), copy=pack)
    disjoint(**fixed, stage1=live["stage1"], copy=pack, decoder=(probs, probs + 641),
             **({"bss": live["bss"]} if early_clear else {}))
    disjoint(**fixed, **live, **({"update": (0xA800, 0x16800)} if updater else {}))
    if not 16 <= size <= 131072 or dest != 0x30000 or not stopped:
        raise ValueError("APP1 placement, length or shutdown")
    # Actual vector writes are a separate conflict probe, never implicitly authorized.
    irq = dict(rx=(0x7FE74, 0x7FE78), event=(0x7FEB4, 0x7FEB8)) if vectors else {}
    disjoint(**fixed, **live, app=(dest, dest + size), **irq)
    disjoint(**fixed, **live, app_runtime=(dest, 0x7F000))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="scratch") as tmp:
        build(Path(sys.argv[1]).resolve(), Path(tmp))
