"""Compress the flasher's data parts on their own, to size the "compress only parts" option.

    python3 -B wifi/m80-size/compress/parts.py wifi.app wifi.map [--upkr PATH]

Parts come from the lld map (symbols by address). Reports raw and Upkr/LZMA sizes per part.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import measure  # noqa: E402

BASE = 0x1C30000


def symbols(map_path):
    out = []
    for line in open(map_path):
        m = re.match(r"\s*([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+(\d+)\s+(.*)$", line)
        if m and ":(" not in m[5] and m[5].strip() != ".text":
            v, s = int(m[1], 16), int(m[3], 16)
            if BASE <= v < BASE + 0x18098 and s:
                out.append((v, s, m[5].strip()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("app")
    ap.add_argument("map")
    ap.add_argument("--upkr", default="scratch/m80/official/bin/upkr")
    args = ap.parse_args()
    app = Path(args.app).read_bytes()
    want = {"SERVER": "SERVER (receiver, session, shadow)", "FONT_B_DATA": "font B", "FONT_XS_DATA": "font XS",
            "ble_rf_tables::PROG": "RF PROG table", "ble_rf_tables::AGC": "RF AGC table",
            "fm1_wifi_wlc::HI": "wlc HI", "fm1_wifi_wlc::C": "wlc C", "mboot::display::GLYPHS": "glyphs"}
    parts = []
    for v, s, n in symbols(args.map):
        for key, label in want.items():
            if n.endswith(key) or n == key:
                parts.append((label, v, s))
        if n.startswith(".Lanon") and s >= 1000:
            parts.append((f"anon {n[-8:]} (pages/strings?)", v, s))
    text_end = 0x18098
    print(f"{'part':44}{'raw':>8}{'upkr-p2':>9}{'lzma1':>8}{'zeros':>8}")
    total = [0, 0]
    for label, v, s in sorted(parts, key=lambda t: -t[2]):
        d = app[v - BASE:v - BASE + s]
        u = len(measure.upkr(d, args.upkr)); z = measure.lzma1(d)
        print(f"{label:44}{s:8d}{u:9d}{z:8d}{d.count(0):8d}")
        total[0] += s; total[1] += min(u, s)
    print("sum of listed parts", total[0], "-> packed", total[1], f"(saves {total[0]-total[1]} before any unpacker)")


if __name__ == "__main__":
    main()
