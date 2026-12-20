"""Run M61's ELF and decoder audits on the full links with the M68 roots."""
from pathlib import Path
import subprocess
import sys
import tempfile

tools, tables = sys.argv[1:]
Path("scratch").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir="scratch") as tmp:
    # Keep M61's own host checks and flags. Only full links have the IO backend.
    source = Path("ble-boot/m61-joint/link/joint.py").read_text()
    start = source.index("for bus in (False, True):")
    end = source.index("if args.rf_object:", start)
    source = (source[:start] + source[end:]).replace("src/'full.c'", "Path('ble-boot/m68-peripheral/link/full.c')")
    runner = Path(tmp)/"joint.py"
    runner.write_text(source)
    subprocess.run([sys.executable, "-B", runner, tools, "ble-boot/m53-boot/staging", tables,
                    "--rf-object", Path(tables)/"m61_rf.o",
                    "--source", "ble-boot/m68-peripheral/ll/ll.c", "--source", "ble-boot/m68-peripheral/radio/radio.c",
                    "--root", "bridge_start", "--root", "bridge_step",
                    "--root", "bridge_stop"], check=True)
