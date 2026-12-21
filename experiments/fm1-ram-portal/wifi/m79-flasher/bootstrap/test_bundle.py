"""Offline checks of the bootstrap split, no browser. Run from the experiment root:
python3 -B wifi/m79-flasher/bootstrap/test_bundle.py"""
import base64
import hashlib
from pathlib import Path
import re
import sys

sys.path.insert(0, "wifi/m79-flasher")
sys.path.insert(0, str(Path(__file__).parent))
import bundle  # noqa: E402
import hub_page  # noqa: E402
import page  # noqa: E402

URL = "https://example.test/ui.js"
for write, hub in [(w, h) for h in (False, True) for w in (False, True)]:
    full = (hub_page.hub_page if hub else page.page)(write)
    boot, ui = bundle.make(full, URL)
    title, markup, code = bundle.split(full)
    # The pin is the SHA-256 of exactly the bundle bytes.
    pin = re.search(r'integrity="sha256-([^"]+)"', boot)[1]
    assert base64.b64decode(pin) == hashlib.sha256(ui).digest()
    # The mode is inside the pinned bundle, so the pin names one mode.
    assert (b"const WRITE=true" in ui) == write and (b"const WRITE=false" in ui) == (not write)
    # Everything the full page had survives in the bundle; the device page keeps none of it.
    assert code.encode() in ui and "Choose the" not in boot and "<script>" not in boot
    assert boot.count("<script") == 1 and 'crossorigin=anonymous' in boot
    # The CSP allows only the one bundle URL: no inline script, no other host.
    assert f'content="script-src {URL}"' in boot and "unsafe" not in boot
    assert len(boot.encode()) < 700, len(boot.encode())
    print("hub" if hub else "plain", "write" if write else "dry", "page", len(full.encode()), "-> boot", len(boot.encode()), "+ bundle", len(ui))

for bad in ("http://x/ui.js", 'https://x/"y.js', "https://x/\n.js"):
    try:
        bundle.make(page.page(False), bad)
        raise SystemExit(f"accepted {bad!r}")
    except ValueError:
        pass
try:
    bundle.make(page.page(False).replace("</script>", "</script><script></script>"), URL)
    raise SystemExit("accepted two scripts")
except ValueError:
    pass
print("bundle checks ok")
