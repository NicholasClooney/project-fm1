"""The Hub-picker flasher page: m79's page plus a Firmware Hub list, derived from page.py so the
default page stays byte-identical. Build it with `build.py --hub`; `python3 -B wifi/m79-flasher/hub_page.py [--write]`
prints it. Nothing in the device code changes; the page only decides which bytes it POSTs to /check.
"""
from pathlib import Path

import page

HERE = Path("wifi/m79-flasher")
# The one place the placement list lives: M81's placements.json (schema in docs/development/hub-picker.md).
COMPAT_URL = ("https://raw.githubusercontent.com/NicholasClooney/project-fm1/main/"
              "experiments/fm1-ram-portal/recovery/hub/report/placements.json")
CATALOG_URL = "https://thefirmwarehub.com/catalog.json"
HUB_BASE = "https://thefirmwarehub.com/"

BOX = """<style>
select,a{font:inherit}
select{box-sizing:border-box;width:100%;background:#1d3540;color:#f6faf9;border:1px solid #8ceac7;border-radius:7px}
a{color:#8ceac7}
small{display:block;color:#b6c8c9}
#hubconf p{white-space:pre-line}
</style>
<button id="hubload" type="button">Choose from the Firmware Hub</button>
<div id="hubbox" hidden>
<p role="status" id="hubmsg"></p>
<input id="hubq" type="search" aria-label="Filter firmware" placeholder="Filter by name or author">
<select id="hubsel" size="7" aria-label="Firmware Hub entries"></select>
<p id="hubnote"></p>
<a id="hubsrc" target="_blank" rel="noopener" hidden>Maker's repository</a>
<button id="hubget" type="button" disabled>Download and analyse</button>
<p role="status" id="hubres"></p>
<div id="hubconf" hidden>
<p id="hubwarn"></p>
<p id="huboccupies"></p>
<p id="huboverwrites"></p>
<p id="hubrisk"></p>
<p id="hubreinstall"></p>
<select id="hubvar" aria-label="Flasher variant"></select>
<p id="hubvartxt"></p>
<label><input id="hubread" type="checkbox" style="width:auto"> I have read this and want to continue.</label>
</div>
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
    t = replace(t, "file.onchange=reset", "file.onchange=()=>{pkg=null;hubClear();hubManual(file.files[0]);reset()}")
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
