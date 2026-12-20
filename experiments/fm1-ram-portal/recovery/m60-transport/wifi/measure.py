"""Run the existing offline link and decoder checks in isolated scratch trees."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import tempfile

src = Path(sys.argv[1]).resolve()
builder = (src / "tools/build.py").read_bytes()
assert hashlib.sha256(builder).hexdigest() == "8d0c3f9a985b1088de1b783d8f457e20b010f01aa39459c47ce7e0f0f49b68dd"
out = Path("scratch/m60")
out.mkdir(parents=True, exist_ok=True)
for mode in ("sta", "ap", "decoder"):
    work = Path(tempfile.mkdtemp(prefix=mode, dir=out))
    print(work, flush=True)
    bench = work / "bench"
    bench.mkdir()
    (bench / "results").mkdir()
    shutil.copytree("ble-boot/sizing/radio/src", bench / "src")
    shutil.copy("ble-boot/sizing/radio/decode.c", bench)
    for name in ("app.c", "feed.h"):
        shutil.copy(Path("recovery/m60-transport/wifi") / name, bench / "src")
    entry = Path("ble-boot/sizing/radio/entry.c").read_text()
    entry = entry.replace("    lcd_init();\n    lcd_fill(0,0,240,240,0);\n    fm1_input_init();", "")
    (bench / "entry.c").write_text(entry)

    # Keep the radio dependency. Disable persistent store in the temporary copy.
    script = Path("ble-boot/sizing/radio/run.py").read_text()
    hook = """        header = base/'bsp/chip/fm1_flash.h'
        header.write_text(header.read_text().replace('section(".ram_text"), noinline, used', 'noinline'))
        for unit in ('wifi_own.c', 'bt_own.c'):
            path = base/'device'/unit
            path.write_text('#define flash_ok 0\\n#define plat_store_load(...) (-1)\\n#define plat_store_save(...) (-1)\\n'
                            + path.read_text() + '\\n#undef flash_ok\\n#undef plat_store_load\\n#undef plat_store_save\\n')
"""
    script = script.replace("        b=base/", hook + "        b=base/")
    script = script.replace("0x01C28000, LENGTH = 0x4C000", "0x01C46000, LENGTH = 0x2E000")
    script = script.replace("0x1c28000", "0x1c46000").replace("0x4c000", "0x2e000")
    script = script.replace("ram_layout =", 'unity_opt = "z"\\nram_layout =')
    if mode == "decoder":
        script = script.replace("0x01C46000", "0x01C20000").replace("0x1c46000", "0x1c20000")
    if mode == "sta":
        script = script.replace("wifi_ap = true", "wifi_ap = false")
    (bench / "run.py").write_text(script)
    subprocess.run([sys.executable, bench / "run.py", src, "L" if mode == "decoder" else "C"], check=True)
    symbols = (work / "obj/symbols").read_text().splitlines()
    names = {line.split()[-1]: int(line.split()[0], 16)
             for line in symbols if line.startswith("01")}
    if mode != "decoder":
        assert names["lab_entry"] == 0x1c46000
        assert names["_pool_end"] <= 0x1c20000
        assert names["_spare_end"] <= 0x1c7fd50
        for symbol in ("wifi_txb", "wifi_rxb", "cursor", "probe_rx", "ble_wl82_rx_irq",
                       "ble_wl82_event_irq", "fm1_rf_burst_run", "plat_net_udp_open"):
            assert symbol in names, symbol
        assert not any(n.startswith("fl_") and n.endswith("_ram") for n in names)
    else:
        assert names["lab_entry"] == 0x1c20000
