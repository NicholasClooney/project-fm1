"""The Hub-picker flasher page: m79's page plus a Firmware Hub list, derived from page.py so the
default page stays byte-identical. Build it with `build.py --hub`; `python3 -B wifi/m79-flasher/hub_page.py [--write]`
prints it. Nothing in the device code changes; the page only decides which bytes it POSTs to /check.
"""
from pathlib import Path

import page

HERE = Path("wifi/m79-flasher")
# The one place the compatibility list lives (schema in docs/development/hub-picker.md). Placeholder
# until M81 publishes the file: change this constant, nothing else.
COMPAT_URL = "https://raw.githubusercontent.com/NicholasClooney/project-fm1/main/docs/compat/fm1-hub-compat.json"
CATALOG_URL = "https://thefirmwarehub.com/catalog.json"
HUB_BASE = "https://thefirmwarehub.com/"

BOX = """<style>
select,a{font:inherit}
select{box-sizing:border-box;width:100%;background:#1d3540;color:#f6faf9;border:1px solid #8ceac7;border-radius:7px}
a{color:#8ceac7}
small{display:block;color:#b6c8c9}
</style>
<button id="hubload" type="button">Choose from the Firmware Hub</button>
<div id="hubbox" hidden>
<p role="status" id="hubmsg"></p>
<input id="hubq" type="search" aria-label="Filter firmware" placeholder="Filter by name or author">
<select id="hubsel" size="7" aria-label="Firmware Hub entries"></select>
<p id="hubnote"></p>
<a id="hubsrc" target="_blank" rel="noopener" hidden>Maker's repository</a>
<label id="hubokrow" hidden><input id="hubok" type="checkbox" style="width:auto"> This version is not verified. Use it anyway.</label>
<button id="hubget" type="button" disabled>Download and analyse</button>
<p role="status" id="hubres"></p>
<small>Firmware list: The Firmware Hub – <a href="https://thefirmwarehub.com" target="_blank" rel="noopener">https://thefirmwarehub.com</a>. Firmware belongs to its makers.</small>
</div>
<p>Or choose a file (works offline):</p>
"""


def hub_page(write):
    t = page.page(write)
    replace = page.replace
    t = replace(t, "<title>FM-1 · Flasher</title>", "<title>FM-1 · Flasher (Hub)</title>")
    t = replace(t, "<h1>Flash Tidepool Sleep 3</h1>", "<h1>Flash an FM-1 firmware</h1>")
    t = replace(t, "Choose the Tidepool Sleep 3 .fwsc.", "Pick a firmware from the Firmware Hub or choose a .fwsc file.")
    t = replace(t, '<input id="file" aria-label="Firmware package"', BOX + '<input id="file" aria-label="Firmware package"')
    t = replace(t, "let plan,last\n", "let plan,last,pkg\n")
    t = replace(t, "check.disabled=!file.files.length", "check.disabled=!pkg")
    t = replace(t, "file.onchange=reset", "file.onchange=()=>{pkg=file.files[0]||null;hubClear();reset()}")
    t = replace(t, "await action(file.files[0])", "await action(pkg)")
    script = (HERE / "hub_core.js").read_text() + (HERE / "hub_ui.js").read_text()
    # Whole-line comments stay in the sources, not in the device image.
    script = "".join(line for line in script.splitlines(True) if not line.lstrip().startswith("//"))
    script = (script.replace("__CATALOG__", CATALOG_URL).replace("__BASE__", HUB_BASE)
              .replace("__COMPAT__", COMPAT_URL))
    return replace(t, "</script>", script + "</script>")


if __name__ == "__main__":
    import sys
    sys.stdout.write(hub_page("--write" in sys.argv))
