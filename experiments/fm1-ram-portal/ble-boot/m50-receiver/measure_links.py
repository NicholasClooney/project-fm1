"""Offline only. Use M46/B objects and M45 compiler wrapper in disposable copies."""
import os
import shutil
from pathlib import Path
import subprocess as sp
import sys
import tempfile

sys.path.insert(0, "ble-boot/sizing/radio")
import measure as m
import rf_trace

here = Path("m50-receiver").resolve()
tc = Path(os.environ["TOOLCHAIN"]) / "bin"
rust = Path(os.environ["PI32V2_RUST"]) / "bin/rustc"
boot = Path("scratch/B")
out = Path("scratch/m45")
out.mkdir(exist_ok=True)
m.prepare_decoder()


def run(*args):
    sp.run(args, check=True)


probe = out / "boot-input"
d = probe / "build/fm1"
(d / "s1").mkdir(parents=True, exist_ok=True)
for item in ("fm1/stage0.syms", "fm1/stage0.bin", "fm1/stage1.ld", "rust/core.o"):
    dst = probe / "build" / item
    dst.parent.mkdir(exist_ok=True)
    shutil.copyfile(boot / "build" / item, dst)
(probe / "tools").mkdir(exist_ok=True)
shutil.copyfile(boot / "tools/pack_stage1.py", probe / "tools/pack_stage1.py")
shutil.copyfile(boot / "tools/bankcb.py", probe / "tools/bankcb.py")
with tempfile.TemporaryDirectory(dir=out) as tmp:
    src = Path(tmp) / "src"
    shutil.copytree(boot / "rust/src", src)
    policy = src / "boot.rs"
    original = policy.read_text()
    policy.write_text(original[:original.index("    if board_hold(KEY_SELECT,1000)")] +
                      (here / "policy.rs").read_text() + "\n}\n")
    run(rust, "--edition=2024", "--crate-name=mboot", "--crate-type=lib", "--cfg", "stage1",
        "--target=pi32v2-unknown-none", "--sysroot", boot / "build/rust/sysroot",
        "-Copt-level=z", "-Ccodegen-units=1", "-Csymbol-mangling-version=v0",
        "-Zunstable-options", "-Cpanic=immediate-abort", "-Cllvm-args=-inline-minsize-hint-threshold=50",
        "-Clinker-plugin-lto", "-Clto=fat", "--emit=obj", src / "lib.rs", "-o", d / "s1/mboot.o")


def build(name, obj):
    s0, init, end, total = m.measure(name, obj, tc, boot=probe, encoder=os.environ["UPKR"])
    raw = init - 0x1c02000
    print(name, s0, raw, total, total - s0, hex(end), end - 0x1c02000,
          16112 - total, 16172 - total + s0, 0x1c09300 - end, flush=True)


def compile_c(src, obj):
    run(tc / "clang", "-target", "pi32v2", "-mcpu=r3", "-Oz", "-ffreestanding",
        "-ffunction-sections", "-fdata-sections", "-c", src, "-o", obj)


# Keep B's PLAY dispatch. No radio means immediate rescue.
fallback = out / "fallback.c"
fallback.write_text("extern void rom_download(void); void rx_loop(void){rom_download();}")
compile_c(fallback, out / "fallback.o")
build("boot", out / "fallback.o")
compile_c(here / "control.c", out / "control.o")
run(rust, "--edition=2024", "--crate-type=lib", "--target=pi32v2-unknown-none",
    "--sysroot", boot / "build/rust/sysroot", "-Copt-level=z", "-Ccodegen-units=1",
    "-Zunstable-options", "-Cpanic=immediate-abort", "-Cllvm-args=-inline-minsize-hint-threshold=50",
    "--emit=obj", here / "receiver.rs", "-o", out / "receiver.o")

# Reuse M45's GATT UUID changes and stack cuts. Replace notification echo by
# a write-with-response characteristic. No writes via Command.
def configure(base):
    att = base / "bt/ble/ble_att.c"
    m.replace(att, "V_MIDI_D[] = {0x16", "V_MIDI_D[] = {0x08")
    m.replace(att, "        err = att_write(", "        if (op == 0x52) return;\n        err = att_write(")


source = Path(sys.argv[1]).resolve()
if "--m47" in sys.argv:
    workspace = tempfile.TemporaryDirectory(dir=out)
    copy = Path(workspace.name) / "rf"
    shutil.copytree(source, copy, ignore=shutil.ignore_patterns(".git", ".toolchain", "__pycache__"))
    rf_trace.transform(copy, "ramp+slim+span+burst")
    source = copy.resolve()

with tempfile.TemporaryDirectory(dir=out) as tmp:
    build("gatt-echo", m.compile_radio(Path(tmp).resolve(), source,
                                       set("gatt log small bare".split())))

m.test_echo = configure
for transfer in (False, True):
    m.ECHO = ("        extern uint8_t receive(const uint8_t *, uint16_t);\n"
              "        return receive(v, n);" if transfer else "        return 0;")
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        unity = m.compile_radio(Path(tmp).resolve(), source,
                                set("gatt log small bare".split()))
        if not transfer:
            build("gatt-radio", unity)
            continue
        test = Path(tmp) / "base/tests/bt/ble_stack_test.c"
        src = test.read_text().split("int main(void)")[0]
        test.write_text(src.replace("0x00, 0xC7", "0x45, 0xC7").replace("== 247", "== 23")
                        .replace("r[j + 2] == 0x16", "r[j + 2] == 0x08")
                        + (here / "central.c").read_text())
        wrapper = Path(tmp) / "host.rs"
        wrapper.write_text(f'#[path="{here}/receiver.rs"] mod receiver;')
        lib = Path(tmp) / "host.a"
        run("rustc", "--edition=2024", "--crate-type=staticlib", wrapper, "-o", lib)
        for part in ("control", "receiver"):
            exe = Path(tmp) / "central"
            run("cc", "-std=c11", "-DBLE_ATT_MTU_MAX=23", "-DBLE_LL_TX_RING=64",
                test, lib if part == "receiver" else here / "control.c", "-o", exe)
            run(exe)
            combined = out / "combined.o"
            run(tc / "ld.lld", "-r", unity, out / (part + ".o"), "-o", combined)
            build("gatt-" + part, combined)
