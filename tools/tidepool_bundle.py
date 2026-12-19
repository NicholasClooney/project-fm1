#!/usr/bin/env python3
"""Bundle the Tidepool browser emulator into one offline HTML file.

  python3 tools/tidepool_bundle.py [EMU_DIR] [OUT_HTML]

EMU_DIR defaults to firmware/tidepool/firmware/build/emu (from `scripts/tidepool-build.sh web`). The page,
app.wasm and both worklets are inlined as data URIs, so the file runs from disk in desktop Chrome. Lives outside
firmware/tidepool on purpose: it is ours, not upstream's."""
import sys
from base64 import b64encode
from pathlib import Path

emu = Path(sys.argv[1] if len(sys.argv) > 1 else "firmware/tidepool/firmware/build/emu")
out = Path(sys.argv[2] if len(sys.argv) > 2 else "firmware/tidepool/firmware/build/Tidepool-BT-Config.html")
HINT = ('<p style="text-align:center;color:inherit">FX 蓝牙 · 长按 HOME 3 秒随机组合</p>'
        '<div class="devicebox">')


def swap(text, old, new):
    """text with old replaced by new; stops when old is missing, so a changed emulator page is noticed"""
    if old not in text:
        raise SystemExit(f"tidepool_bundle: {old!r} not found: the emulator page changed")
    return text.replace(old, new)


page = (emu / "index.html").read_text()
page = swap(page, '<link rel="stylesheet" href="../fonts/fonts.css">', "")
page = swap(page, "Switch on", "开启 Tidepool BT Config")
page = swap(page, '<div class="devicebox">', HINT)
for name in ("app.wasm", "app_worklet.js", "worklet.js"):
    if name == "app_worklet.js":
        data = b"\n".join((emu / "parts" / f).read_bytes() for f in ("parts_worklet.js", "resample_worklet.js"))
    else:
        data = (emu / name).read_bytes()
    mime = "application/wasm" if name.endswith("wasm") else "text/javascript"
    page = swap(page, f'"{name}"', f'"data:{mime};base64,{b64encode(data).decode()}"')
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(page)
print(f"wrote {out} ({out.stat().st_size} bytes)")
