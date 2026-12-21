"""Size map of a flasher ELF (M80): bytes per module group, biggest symbols, rodata strings.

    python3 -B wifi/m80-size/sizemap.py scratch/m80/default-dry/wifi.elf [--top N]

Needs TOOLCHAIN (llvm-nm). The build is fat LTO, so many small functions are inlined into
`App::run` and `Flasher::start`; their bytes show under the caller. Marginal numbers from
build_variant.py are the reliable per-feature cost.
"""
import os
from pathlib import Path
import re
import subprocess
import sys

GROUPS = [  # first match wins; matched against the demangled symbol
    ("rf-tables (ble_rf_tables, fm1_rf_cal)", r"ble_rf_tables|fm1_rf_cal"),
    ("rf-code (fm1_ble_rf)", r"fm1_ble_rf"),
    ("wifi-blob-tables (fm1_wifi_wlc, fm1_wifi)", r"fm1_wifi_wlc|fm1_wifi::"),
    ("wifi stack (wifi_sta/ip/crypto/sha1hw/frames/net/network)", r"wifi_sta|wifi_ip|wifi_crypto|sha1hw|::frames|wifi::net::|wifi::network|wifilist|::wire"),
    ("tcp/http (tcp, http, receiver parts)", r"wifi::tcp|wifi::http|peer_fin|tcp_stats|progress"),
    ("flasher (receiver, install, guard, device, upload, config, session_key)", r"wifi::receiver|wifi::install|wifi::guard|wifi::device|wifi::upload|wifi::config|wifi::session_key|wifi::mode"),
    ("QR", r"wifi::qr|::qr"),
    ("fonts", r"font_data|display::GLYPHS|FONT"),
    ("display/canvas", r"kit::canvas|mboot::display|screens"),
    ("kit misc (log, keys, mem, app)", r"kit::|mboot::"),
    ("App::run + other wifi::App", r"wifi::App|app_start|app_crash|wifi::"),
]


def nm(elf):
    llvm = Path(os.environ["TOOLCHAIN"])
    out = subprocess.check_output([llvm / "bin/llvm-nm", "-S", "-C", elf], text=True)
    rows = []
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and re.fullmatch(r"[0-9a-f]+", parts[1]):
            rows.append((int(parts[1], 16), parts[2], parts[3]))
    return rows


def main():
    elf = sys.argv[1]
    top = int(sys.argv[sys.argv.index("--top") + 1]) if "--top" in sys.argv else 25
    rows = nm(elf)
    code = [r for r in rows if r[1] in "tTrRdD"]
    bss = [r for r in rows if r[1] in "bB"]
    for title, items in (("FLASH (.text incl. rodata)", code), ("RAM (.bss)", bss)):
        totals, covered = {}, 0
        for size, _, name in items:
            for group, pat in GROUPS:
                if re.search(pat, name):
                    totals[group] = totals.get(group, 0) + size
                    break
            else:
                totals["other"] = totals.get("other", 0) + size
            covered += size
        print(f"\n## {title}: {covered} B in named symbols")
        for g, s in sorted(totals.items(), key=lambda x: -x[1]):
            print(f"{s:8d}  {g}")
        print(f"\n### top {top} symbols")
        for size, t, name in sorted(items, reverse=True)[:top]:
            print(f"{size:8d} {t} {name[:110]}")


if __name__ == "__main__":
    main()
