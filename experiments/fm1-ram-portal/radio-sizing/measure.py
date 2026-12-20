"""Offline M45 link probes. Run inside fm1-ram-portal with M44 boot objects."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CONFIG = """name = "PROBE"
id_prefix = "FM-1_11"
usb_manufacturer = "Bench"
usb_product = "LAB"
usb_audio_in = false
usb_audio_out = false
words = "words.tsv"
ram_layout = "packed"
unity_opt = "z"
ble = true
ble_stack = "own"
ble_diag = false
ble_remote = true
ble_pairing = false
"""
ENTRY = """
static volatile uint32_t frames, bytes_seen;
void rx_loop(void) {
    fm1_time_init();
    ble_start();
    for (;;) {
        ble_poll();
        const uint8_t *p;
        uint32_t n;
        if (br_frame(&p, &n)) { frames++; bytes_seen += n; br_done(); }
    }
}
"""
ECHO = """
        if (!n || n > batt.mtu - 3u)
            return ATT_ERR_VAL_LEN;
        if (!batt.ccc_midi || ble_ll_tx_room() < n + 3u + BLE_ATT_RESERVE)
            return 0x11;
        batt.buf[0] = 0x1B;
        ble_wr16(batt.buf + 1, H_MIDI_IO);
        ble_cpy(batt.buf + 3, v, n);
        return ble_ll_send(L2CAP_CID_ATT, batt.buf, n + 3u) ? 0 : 0x11;
"""
# These empty bodies are attribution controls, never receiver candidates.
STUBS = {
    "rf": ("bsp/chip/fm1_ble.h", "fm1_ble_rf_init"),
    "cal": ("bsp/chip/fm1_ble_rf.h", "fm1_rfc_before_187"),
    "irq": ("bt/ble/ble_hw_wl82.c", "ble_wl82_rx_irq ble_wl82_event_irq"),
    "ll": ("bt/ble/ble_ll.c", "ble_ll_hw_rx ble_ll_hw_event_end"),
    "ctrl": ("bt/ble/ble_ll.c", "ll_rx_ctrl"),
    "host": ("bt/ble/ble_host.c", "ble_host_rx ble_host_event"),
    "att": ("bt/ble/ble_att.c", "ble_att_rx ble_att_event"),
    "midi": ("bt/ble/ble_att.c", "ble_att_midi_packet att_midi_out"),
    "log": ("device/radio.c", "shim_log"),
}


def replace(path, old, new, count=1):
    src = path.read_text()
    if src.count(old) != count:
        raise ValueError(f"{path}: expected {count} occurrences of {old}")
    path.write_text(src.replace(old, new))


def body(path, name, code=""):
    src = path.read_text()
    match = re.search(r"^\w[^;\n]*\b" + name + r"\([^;\n]*\n\{\n", src, re.M)
    if not match:
        raise ValueError(name)
    path.write_text(src[:match.end()] + code + src[src.index("\n}", match.end()):])


def test_echo(base):
    test = base / "tests/bt/ble_stack_test.c"
    src = test.read_text().split("int main(void)")[0]
    test.write_text(src.replace("0x00, 0xC7", "0x45, 0xC7").replace("== 247", "== 23").replace("answer 247", "answer 23")
                    + (HERE / "echo_test.c").read_text())
    exe = base / "echo_test"
    subprocess.run(["cc", "-std=c11", "-DBLE_ATT_MTU_MAX=23", "-DBLE_LL_TX_RING=64",
                    test, "-o", exe], check=True)
    subprocess.run([exe], check=True)


def compile_radio(work, source, cuts):
    base = work / "base"
    shutil.copytree(source, base, ignore=shutil.ignore_patterns(".git", ".toolchain", "__pycache__"))
    app = work / "sizing"
    shutil.copytree(HERE / "src", app)
    (app / "fm1.toml").write_text(CONFIG)
    build = base / "tools/build.py"
    src = build.read_text()
    if hashlib.sha256(build.read_bytes()).hexdigest() != "8d0c3f9a985b1088de1b783d8f457e20b010f01aa39459c47ce7e0f0f49b68dd":
        raise ValueError("unexpected fm1-base builder")
    start = src.index("    fm1pkg_make.SDK = a.sdk")
    build.write_text(src[:start] + "    OUT.mkdir(parents=True, exist_ok=True)\n    generate()\n"
                     + src[src.index('    img, syms, dis, rt = build_app()'):])
    replace(build, '    tc_all(*units, *b_units)', '    tc_all(units[3])\n    raise SystemExit(0)')
    replace(build, '"-ffunction-sections"', '"-ffunction-sections", "-fdata-sections"', src.count('"-ffunction-sections"'))
    replace(base / "bsp/chip/fm1_flash.h", 'section(".ram_text"), noinline, used', 'noinline')
    bt = base / "device/bt_own.c"
    replace(bt, "if (plat_store_save(OBJ_BLE, &own, sizeof own))", "if (0)")
    replace(bt, "if (plat_store_load(OBJ_BLE, &own, sizeof own) != (int)sizeof own || own.magic != OWN_MAGIC)", "if (1)")
    for cut in cuts & STUBS.keys():
        path, names = STUBS[cut]
        for name in names.split():
            body(base / path, name)
    flags = "#define CASE_E 1\n#define LAB 5\n"
    entry = ENTRY
    if "small" in cuts:
        flags += "#define BLE_ATT_MTU_MAX 23u\n#define BLE_LL_TX_RING 64u\n"
    if "bare" in cuts:
        # No application crash log, audio or input timer to suspend in boot.
        body(base / "device/radio.c", "radio_begin")
        body(base / "device/radio.c", "radio_settle")
    if "sysex" in cuts:
        replace(bt, "br_pkt(own_in[oi_r % IQ].pkt, fm1_ms)", "0")
        entry = entry[:entry.index("        const")] + "    }\n}\n"
    if "gatt" in cuts:
        att = base / "bt/ble/ble_att.c"
        replace(base / "bt/ble/ble_host.h", "0x00, 0xC7", "0x45, 0xC7")
        replace(att, "0xF3, 0x6B", "0x45, 0x6B", 2)
        replace(att, "        ble_att_midi_packet(v, n);\n        return 0;", ECHO)
        body(att, "att_midi_out")
        body(bt, "ble_poll", "    if (ble_state != BLE_OFF) radio_settle(1);")
        entry = "void rx_loop(void) { fm1_time_init(); ble_start(); for (;;) ble_poll(); }"
        if "bare" in cuts:
            test_echo(base)
    unity = base / "device/unity.c"
    unity.write_text(flags + unity.read_text() + "\n" + entry)
    subprocess.run([sys.executable, build, "sizing"], cwd=work, check=True, stdout=subprocess.DEVNULL)
    return app / "build/unity.o"


def prepare_decoder():
    # Keep the stock byte-for-byte check. Skip the exhaustive corruption loop.
    boot = Path("scratch/B")
    src = (boot / "tests/upkr_test.rs").read_text()
    check = Path("scratch/m45/check.rs")
    check.parent.mkdir(exist_ok=True)
    check.write_text(src[:src.index("    // The checksum is all")] + "}\n")
    subprocess.run(["rustc", "--edition", "2024", "-O", "--extern",
                    f"mboot={boot}/build/host/tool/libmboot.rlib", check, "-o", check.with_suffix("")],
                   check=True)


def prepare_strip(work, source="scratch/B"):
    boot = work / "strip"
    shutil.copytree(source, boot, ignore=shutil.ignore_patterns(".git"))
    src = boot / "rust/src"
    replace(src / "display.rs", "FOUND.set(Some(probe()));", "")
    replace(src / "boot.rs", "if !MOUNTED.read() {rom_download()}", "if MOUNTED.read() {")
    replace(src / "boot.rs", "    }\n    rom_download()\n}",
            "    }\n    }\n    if display::init(BOARD) {display::rect(0,0,240,16,RED);hal_delay_us(1000000);}\n    rom_download()\n}")
    subprocess.run(["make", "build/fm1/stage1.ld", "build/fm1/stage0.syms"], cwd=boot,
                   check=True, stdout=subprocess.DEVNULL)
    return boot


def measure(name, obj, tools, boot=Path("scratch/B"), *, encoder=None, layout=None):
    out = Path("scratch/m45") / name
    out.parent.mkdir(exist_ok=True)
    build = boot / "build"
    d = build / "fm1"
    ld = (d / "stage1.ld").read_text().replace("*(.text ", "*(.ram_text* .text ").replace("*(.bss ", "*(.noinit* .pool* .bss ")
    script = out.with_suffix(".ld")
    script.write_text(layout(ld) if layout else ld.replace("0x1c0a800", "0x1c30000").replace("__stage0_limit", "0x1c30000"))
    elf, raw, pack = [out.with_suffix(s) for s in (".elf", ".bin", ".pack")]
    copy = tools / "llvm-objcopy"
    weak = out.with_suffix(".o")
    subprocess.run([copy, *("--weaken-symbol=" + s for s in ("memcpy", "memset", "memcmp")), obj, weak], check=True)
    link = [tools / "ld.lld", "-mllvm", "-inline-minsize-hint-threshold=50", "--plugin-opt=O3",
                    "--relax", "--gc-sections", "--just-symbols=" + str(d / "stage0.syms"), "-T", script,
                    "-Map", out.with_suffix(".map"), "-o", elf, d / "s1/mboot.o", build / "rust/core.o", weak]
    if name in ("gatt-log-small-bare", "with-strip"):
        stock = out.with_suffix(".stock.ld")
        stock.write_text(ld)
        attempt = subprocess.run([stock if arg == script else arg for arg in link],
                                 capture_output=True, text=True)
        if not attempt.returncode or "stage 1 runs into stage 0" not in attempt.stderr:
            raise ValueError(f"unexpected stock link: {attempt.stderr}")
    subprocess.run(link, check=True)
    subprocess.run([copy, "-O", "binary", "-j", ".text", elf, raw], check=True)
    subprocess.run([sys.executable, build.parent / "tools/pack_stage1.py", raw, pack], check=True,
                   env=dict(os.environ, UPKR=encoder or str(HERE / "greedy.py")))
    subprocess.run(["scratch/m45/check", pack, raw], check=True, stdout=subprocess.DEVNULL)
    symbols = subprocess.check_output([tools / "llvm-nm", elf], text=True)
    end = int(re.search(r"^(\w+) . __ram_end$", symbols, re.M)[1], 16)
    s0 = (d / "stage0.bin").stat().st_size
    total = s0 + pack.stat().st_size
    init = 0x1c02000 + s0 + raw.stat().st_size
    if init != int(re.search(r"^(\w+) . __payload_end$", symbols, re.M)[1], 16):
        raise ValueError("unexpected section layout")
    if "gatt" in name or name == "with-strip":
        for sym in ("ble_wl82_rx_irq", "ble_wl82_event_irq", "ble_ll_send", "fm1_ble_rf_exec", "rx_loop"):
            if not re.search(r" " + sym + "$", symbols, re.M):
                raise ValueError(sym)
    if encoder:
        return s0, init, end, total
    print(name, s0, raw.stat().st_size + s0, total, 25507 - total, hex(init), hex(end), end - 0x1c09300)
    if name == "base" and hashlib.sha256(raw.read_bytes()).hexdigest() != "2b0553461a7473f10e195c758d4e4f09591dc1e64444e249857280a2edcaf759":
        raise ValueError("M44 baseline drift")


if __name__ == "__main__":
    tools = Path(os.environ["TOOLCHAIN"]).resolve() / "bin"
    os.environ.update(FM1B_TOOLCHAIN="open", FM1B_OPEN_TC=str(tools), JIELI_TOOLCHAIN=str(tools.parent))
    prepare_decoder()
    cases = ["base", *STUBS, "sysex", "small", "irq-rf", "gatt", "gatt-log-small",
             "gatt-log-small-bare"]
    print("case stage0 raw packed saved init_end ram_end ram_over")
    for name in sys.argv[2:] or cases:
        if name not in cases:
            raise ValueError(name)
        with tempfile.TemporaryDirectory(dir="scratch") as tmp:
            obj = compile_radio(Path(tmp).resolve(), Path(sys.argv[1]).resolve(), set(name.split("-")))
            measure(name, obj, tools)
            if name == "gatt-log-small-bare":
                measure("with-strip", obj, tools, prepare_strip(Path(tmp).resolve()))
