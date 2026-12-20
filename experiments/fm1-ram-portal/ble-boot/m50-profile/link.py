"""M47 sensitivity links. Run from the experiment with private M45 scratch."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, "ble-boot/sizing/radio")
import measure
import rf_trace
import test_rf

BASE = "ramp+slim+span+burst"
BARE = "gatt-log-small-bare"


def variant(tree, case):
    chip = tree / "bsp/chip"
    h = chip / "fm1_ble_rf.h"
    table = chip / "ble_rf_tables_v15.h"
    data = rf_trace.program(table)
    rf_trace.transform(tree, BASE)
    if case == "repeat":
        # Only group 6. All replay targets precede it. Preserve raw before live edits.
        out = bytearray()
        group = prev = None
        for _, p in rf_trace.records(data):
            if p[0] == 0x90:
                group = p[1]
            out.extend(b"\x7f" if group == 6 and p[0] < 64 and p == prev else p)
            prev = p
        # Encode the unchanged prefix and suffix together first. Locate group 6
        # from the original records to avoid parsing new opcodes with M47.
        marks = {p[1]: i for i, p in rf_trace.records(data) if p[0] == 0x90}
        old = data[marks[6]:marks[7]]
        new = out[marks[6]:marks[7] - (len(data) - len(out))]
        packed = rf_trace.encode(data, set(BASE.split("+")))
        assert packed.count(old) == 1
        measure.replace(table, ",".join(map(str, old)), ",".join(map(str, new)))
        measure.replace(table, f"ble_rf_prog[{len(packed)}]",
                        f"ble_rf_prog[{len(packed)-len(old)+len(new)}]")
        measure.replace(h, "last = 0, v, a,", "last = 0, raw = 0, v, a = 0,")
        measure.replace(h, "a = ble_rf_addr[op];\n            v = fm1_rf_u32(p + pc + 1);",
                        """if (op == 127) ++pc;
            else {
                a = ble_rf_addr[op];
                raw = fm1_rf_u32(p + pc + 1);
                pc += 5;
            }
            v = raw;""")
        measure.replace(h, "nt = rmw = 0;\n            pc += 5;", "nt = rmw = 0;")
    elif case == "outline":
        for func in ("fm1_ble_rf_burst", "fm1_ble_rf_wwg", "fm1_ble_rf_lut2"):
            measure.replace(h, "static uint32_t " + func + "(",
                            "static __attribute__((noinline)) uint32_t " + func + "(")
    elif case == "init":
        measure.replace(chip / "fm1_ble.h", "static void fm1_ble_rf_init(",
                        "static __attribute__((noinline)) void fm1_ble_rf_init(")
    elif case in ("cal", "joint"):
        measure.replace(chip / "fm1_rf_cal.h", "static int fm1_rfc_rx_tune(",
                        "static __attribute__((noinline)) int fm1_rfc_rx_tune(")
    if case in ("ctrl", "joint"):
        measure.replace(tree / "bt/ble/ble_ll.c", "static void ll_rx_ctrl(",
                        "static __attribute__((noinline)) void ll_rx_ctrl(")


def run(source, cases):
    tools = Path(os.environ["TOOLCHAIN"]).resolve() / "bin"
    os.environ.update(FM1B_TOOLCHAIN="open", FM1B_OPEN_TC=str(tools), JIELI_TOOLCHAIN=str(tools.parent))
    measure.prepare_decoder()
    test_rf.CASES = ["base", "repeat", "outline"]
    test_rf.transform = variant
    test_rf.check(source)
    for case in cases:
        with tempfile.TemporaryDirectory(dir="scratch") as tmp:
            work = Path(tmp).resolve()
            tree = work / "input"
            shutil.copytree(source, tree, ignore=shutil.ignore_patterns(".git", ".toolchain", "__pycache__"))
            variant(tree, case)
            cuts = set(BARE.split("-"))
            if case == "noradio":
                cuts.add("rf")
            obj = measure.compile_radio(work, tree, cuts)
            boot = Path("scratch/B")
            if case == "decoder":
                boot = shutil.copytree(boot, work / "boot")
                measure.replace(boot / "rust/src/upkr.rs", "(256 - prob) * high + low - prob",
                                "self.state - prob * (high + 1)")
                subprocess.run(["make", "build/fm1/stage1.ld", "build/fm1/stage0.syms", "build/upkr-test"],
                               cwd=boot, check=True, stdout=subprocess.DEVNULL)
            name = BARE if case == "reference" else "m50-gatt-" + case
            if case == "noradio":
                name = "m50-noradio"
            s0, init, end, total = measure.measure(name, obj, tools, boot, encoder=os.environ["UPKR"])
            print(case, s0, init-0x1c02000, total, end-0x1c09300, flush=True)
            if case == "reference":
                assert (s0, init, end, total) == (2516, 0x1c090e8, 0x1c0a1a8, 19703)
            if case == "decoder":
                subprocess.run([boot / "build/upkr-test", f"scratch/m45/{name}.pack",
                                f"scratch/m45/{name}.bin"], check=True)


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("source", type=Path)
    cases = ("reference", "repeat", "outline", "cal", "ctrl", "init", "joint", "noradio", "decoder")
    parser.add_argument("--case", action="append", choices=cases)
    args = parser.parse_args()
    run(args.source.resolve(), args.case or cases)
