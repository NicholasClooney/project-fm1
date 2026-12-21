# SPDX-License-Identifier: MIT
"""Headless Chrome: the bootstrap page loads a mocked GitHub Pages bundle, then runs the phase3 protocol.

    uv run --with playwright python3 -B wifi/m79-flasher/bootstrap/test_browser.py   (experiment root)

The device is the phase3 host on loopback (its protocol, its synthetic flash). GitHub Pages is a
mock: every request to another host is answered by this script or aborted, so no live network is
used. Replies get the `dry` and `denied` fields the real flasher adds. CHROME overrides the browser path.
"""
import json
import os
from pathlib import Path
import sys

from playwright.sync_api import Error as PlaywrightError, sync_playwright, expect

sys.path.insert(0, "wifi/phase3")
sys.path.insert(0, "wifi/m79-flasher")
sys.path.insert(0, str(Path(__file__).parent))
import bundle  # noqa: E402
import page as flasher_page  # noqa: E402
from http_tests import fixture, server  # noqa: E402

PAGES = "https://pages.test/flasher-ui-{mode}.js"
CORS = {"access-control-allow-origin": "*", "content-type": "text/javascript"}


def scenario(browser, device, write, serve_bundle, tamper=False, replies_dry=True):
    """One page load. serve_bundle: 'ok', 'down' (abort). Returns (page, log)."""
    url = PAGES.format(mode="write" if write else "dry")
    boot, ui = bundle.make(flasher_page.page(write), url)
    served = ui.replace(b"Request failed", b"Request FAILED") if tamper else ui
    log = {"external": [], "posts": [], "errors": []}
    tab = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
    tab.on("pageerror", lambda exc: log["errors"].append(str(exc)))

    def route(r):
        try:
            handle(r)
        except PlaywrightError:  # the tab was closed while a request was in flight
            pass

    def handle(r):
        req = r.request
        if req.url.startswith(device):
            if req.method == "GET":
                return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=boot)
            log["posts"].append(req.url)
            body = r.fetch().json()
            body.update(dry=replies_dry, denied=0)
            body.setdefault("erased", 0)
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(body))
        log["external"].append(req.url)
        if req.url != url or serve_bundle == "down":
            return r.abort()
        r.fulfill(status=200, body=served, headers=CORS,
                  content_type="text/javascript")

    tab.route("**/*", route)
    tab.goto(device + "/#TEST_123")
    return tab, log


def upload(tab, status, text):
    tab.set_input_files("#file", dict(name="mock.fwsc", buffer=fixture.package(),
                                      mimeType="application/octet-stream"))
    tab.click("#check")
    expect(tab.locator("#range")).to_contain_text("0x4000")
    tab.click("#apply")
    expect(status).to_contain_text(text, timeout=60000)


def stays_on_loading(tab, log):
    """A blocked or missing bundle leaves the loading text, no UI, and sends nothing to the device."""
    tab.wait_for_timeout(1500)
    assert "Loading the flasher page" in tab.inner_text("body")
    assert tab.locator("#file").count() == 0 and not log["posts"], log


with server() as base, sync_playwright() as pw:
    device = base.split("/#")[0]
    browser = pw.chromium.launch(executable_path=os.environ.get(
        "CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        headless=True, args=["--disable-background-networking"])

    # 1. Dry mode end to end through the mocked bundle (only the one pinned URL leaves the device).
    tab, log = scenario(browser, device, False, "ok")
    status = tab.get_by_role("status")
    expect(tab.locator("h1")).to_have_text("Flash Tidepool Sleep 3")
    assert tab.title() == "FM-1 · Flasher"
    upload(tab, status, "Dry run done")
    assert log["external"] == [PAGES.format(mode="dry")] and not log["errors"], log
    assert tab.evaluate("innerWidth === 390 && document.documentElement.scrollWidth <= innerWidth")
    print("dry:", status.inner_text())
    tab.close()

    # 2. Write mode bundle against a device that answers dry: the page refuses (modes must match).
    tab, log = scenario(browser, device, True, "ok", replies_dry=True)
    tab.set_input_files("#file", dict(name="mock.fwsc", buffer=fixture.package(),
                                      mimeType="application/octet-stream"))
    tab.click("#check")
    expect(tab.get_by_role("status")).to_contain_text("Request failed")
    expect(tab.locator("#apply")).to_be_hidden()
    tab.close()

    # 3. Write bundle with a write-mode device reply works.
    tab, log = scenario(browser, device, True, "ok", replies_dry=False)
    upload(tab, tab.get_by_role("status"), "sectors written and verified")
    tab.close()

    # 4. Failures never run the UI: one changed byte (SRI), no internet. A missing CORS header cannot be mocked: Playwright adds it
    # to fulfilled responses. test_bundle.py asserts the script tag carries crossorigin instead.
    for label, kw in [("tampered", dict(serve_bundle="ok", tamper=True)),
                      ("offline", dict(serve_bundle="down"))]:
        tab, log = scenario(browser, device, False, **kw)
        stays_on_loading(tab, log)
        print(label, "-> stays on the loading text, nothing sent to the device")
        tab.close()

    # 5. The CSP refuses any other script, even from the same bundle host.
    tab, log = scenario(browser, device, False, "ok")
    expect(tab.locator("#file")).to_be_visible()
    blocked = tab.evaluate("""() => new Promise(done => {
        const s = document.createElement('script'); s.src = 'https://pages.test/other.js'
        s.onload = () => done('ran'); s.onerror = () => done('blocked'); document.head.append(s)})""")
    assert blocked == "blocked", blocked
    tab.close()
    browser.close()
print("bootstrap browser checks ok")
