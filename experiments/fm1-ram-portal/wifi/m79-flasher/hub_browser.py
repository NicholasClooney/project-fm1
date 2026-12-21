"""Headless-Chrome test of the Hub-picker page against the flasher's real receiver and engine
(hub_host.rs, RAM flash) and a MOCKED Firmware Hub: no live Hub, no device, no window focus.

    uv run --no-project --with playwright python3 -B wifi/m79-flasher/hub_browser.py

Run from the experiment root. CHROME overrides the Chrome path. Waits are on conditions with a generous
deadline; nothing sleeps. Fixture packages come from fixture_real.py (synthetic bytes, never committed).
"""
import contextlib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path("wifi/m79-flasher")
sys.path.insert(0, str(HERE.resolve()))
import hub_page  # noqa: E402

DEADLINE = 60000
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def fixture(case=""):
    return subprocess.check_output([sys.executable, "-B", str(HERE / "fixture_real.py"), case])


import fixture_real  # noqa: E402

# Distinct identities give distinct SHA-256s, which is what placements.json is keyed by.
PACKAGES = {name: fixture_real.package(case, b"FM-1_86%02d" % n) for n, (name, case) in enumerate(
    [("good", ""), ("maybe", ""), ("bad", ""), ("broken", "head-junk"), ("tamper", ""), ("wide", "one"), ("legacy", "")])}


def entry(key, **extra):
    id, data = key, PACKAGES[key]
    return dict(id=id, name=id.capitalize() + " Synth", author="maker-" + id, version="1.0", source="https://github.com/m/" + id,
                devices=["m-vave-fm-1"], pkg=f"fw/{id}-1.0.fwsc", size=len(data),
                sha256=hashlib.sha256(data).hexdigest(), beta=False, linkOnly=False) | extra


CATALOG = {"license": {"license": "CC-BY-4.0"}, "firmwares": [
    entry("good"), entry("maybe"), entry("bad"), entry("broken"), entry("legacy"),
    entry("tamper", sha256="0" * 64),
    entry("wide", devices=["m-vave-smk-37-pro"]),  # another device: never listed
    entry("good", id="link",  name="Link only", pkg="https://elsewhere.example/x.fwsc", linkOnly=True),
]}
# M81's placements.json, trimmed (hub_placements_fixture.json: notices, one ok, one no-run, one needs-review
# entry, all real), with each entry re-keyed to a mock package's catalog hash.
PLACE = json.loads((HERE / "hub_placements_fixture.json").read_text())
OK, NO, REVIEW, LEGACY = PLACE["versions"]  # LEGACY keeps the old "affects" field name
NOTICES = PLACE["notices"] | {"risk": PLACE["notices"]["risk"] + " (loaded)"}  # differs from the built-in copy
COMPAT = PLACE | {"notices": NOTICES, "versions": [LEGACY | {"sha256": hashlib.sha256(PACKAGES["legacy"]).hexdigest()},
                               OK | {"sha256": hashlib.sha256(PACKAGES["good"]).hexdigest()},
                               OK | {"sha256": hashlib.sha256(PACKAGES["broken"]).hexdigest()},
                               OK | {"sha256": "0" * 64},  # the tampered entry's catalog hash
                               NO | {"sha256": hashlib.sha256(PACKAGES["bad"]).hexdigest()},
                               REVIEW | {"sha256": hashlib.sha256(PACKAGES["maybe"]).hexdigest()}]}
CORS = {"access-control-allow-origin": "*"}


@contextlib.contextmanager
def host(mode, page_text):
    with tempfile.TemporaryDirectory(dir="scratch") as tmp:
        tmp = Path(tmp)
        binary, html = tmp / "hub_host", tmp / "page.html"
        html.write_text(page_text)
        subprocess.run(["rustc", "--edition=2024", "-O", str(HERE / "hub_host.rs"), "-o", binary], check=True)
        with subprocess.Popen([binary, "0", html, mode], stdout=subprocess.PIPE, text=True) as proc:
            try:
                url = proc.stdout.readline().strip()
                assert url.startswith("http://127.0.0.1:"), url
                yield url
            finally:
                proc.terminate()


class Hub:
    """The mocked Hub and compatibility list. Anything else off-host is refused and recorded."""

    def __init__(self, page, down=False):
        self.catalog_reads = 0
        self.stray = []
        page.route("**/*", self.route)
        self.down = down

    def route(self, route):
        url = route.request.url
        if url.startswith("http://127.0.0.1:"):
            return route.continue_()
        if self.down:
            return route.abort()
        if url == hub_page.CATALOG_URL:
            self.catalog_reads += 1
            return route.fulfill(json=CATALOG, headers=CORS)
        if url == hub_page.COMPAT_URL:
            return route.fulfill(json=COMPAT, headers=CORS)
        if url.startswith(hub_page.HUB_BASE + "fw/"):
            name = url.rsplit("/", 1)[1].split("-")[0]
            return route.fulfill(body=PACKAGES[name], headers=CORS | {"content-type": "application/octet-stream"})
        self.stray.append(url)
        route.abort()


def labels(page):
    return page.locator("#hubsel option").all_inner_texts()


def pick(page, name):
    page.select_option("#hubsel", label=next(t for t in labels(page) if t.startswith(name)))


def scenario(browser, url, mode):
    write = mode == "write"
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    hub = Hub(page)
    page.goto(url)
    expect(page.locator("#hubbox")).to_be_hidden()
    page.click("#hubload")
    expect(page.locator("#hubmsg")).to_contain_text("6 FM-1 firmwares", timeout=DEADLINE)
    # Supported first, then unverified, then unsupported; other devices and link-only entries are absent.
    assert labels(page) == ["Broken Synth 1.0 · supported", "Good Synth 1.0 · supported", "Legacy Synth 1.0 · supported", "Tamper Synth 1.0 · supported",
                            "Maybe Synth 1.0 · unverified", "Bad Synth 1.0 · unsupported"], labels(page)
    page.fill("#hubq", "maker-go")
    assert labels(page) == ["Good Synth 1.0 · supported"]
    page.fill("#hubq", "")

    # A file from the picker gets the four generic notices (the loaded ones) and no numbers; Check stays locked.
    page.set_input_files("#file", dict(name="x.fwsc", buffer=PACKAGES["good"], mimeType="application/octet-stream"))
    expect(page.locator("#hubconf")).to_be_visible()
    for k in ("occupies", "overwrites", "risk", "reinstall"):
        assert page.inner_text("#hub" + k) == NOTICES[k], k
    expect(page.locator("#hubvar")).to_be_hidden()
    expect(page.locator("#hubvartxt")).to_have_text("")
    expect(page.locator("#check")).to_be_disabled()
    page.check("#hubread")
    expect(page.locator("#check")).to_be_enabled()
    page.uncheck("#hubread")
    expect(page.locator("#check")).to_be_disabled()
    pick(page, "Bad")
    expect(page.locator("#hubconf")).to_be_hidden()

    # Old field name: "affects" still shows as the impact.
    pick(page, "Legacy")
    page.click("#hubget")
    expect(page.locator("#hubvartxt")).to_contain_text("Overwrites: AMB-1 panel settings", timeout=DEADLINE)
    pick(page, "Bad")

    pick(page, "Bad")
    expect(page.locator("#hubnote")).to_contain_text("no 14-sector run")
    expect(page.locator("#hubget")).to_be_disabled()
    # Unverified: downloadable, but only after the notice, which says nothing about a slot.
    pick(page, "Maybe")
    expect(page.locator("#hubget")).to_be_enabled()
    page.click("#hubget")
    expect(page.locator("#hubconf")).to_be_visible(timeout=DEADLINE)
    expect(page.locator("#hubwarn")).to_contain_text("Not verified")
    expect(page.locator("#hubvar")).to_be_hidden()
    expect(page.locator("#hubvartxt")).to_contain_text("No reviewed flasher placement")
    expect(page.locator("#check")).to_be_disabled()
    pick(page, "Good")
    expect(page.locator("#hubconf")).to_be_hidden()
    expect(page.locator("#hubsrc")).to_have_attribute("href", "https://github.com/m/good")

    for name, why in [("Tamper", "SHA-256 differs"), ("Broken", "unknown metadata")]:
        pick(page, name)
        page.click("#hubget")
        expect(page.locator("#hubres")).to_contain_text("Not sent: " + why, timeout=DEADLINE)
        expect(page.locator("#check")).to_be_disabled()

    pick(page, "Good")
    page.click("#hubget")
    expect(page.locator("#hubres")).to_contain_text("FM-1_8600 passes", timeout=DEADLINE)
    expect(page.locator("#hubres")).to_contain_text("ota.bin 13739 B is checked and never written")
    # Required notice: M81's four texts verbatim and the variant's numbers; Check stays locked until read.
    expect(page.locator("#hubconf")).to_be_visible()
    for k in ("occupies", "overwrites", "risk", "reinstall"):
        assert page.inner_text("#hub" + k) == NOTICES[k], k
    expect(page.locator("#hubwarn")).to_have_text("")
    assert page.locator("#hubvar option").all_inner_texts() == ["packed (56 KiB)", "unpacked (124 KiB)"]
    expect(page.locator("#hubvartxt")).to_contain_text("Range: 0xCE000-0xDBFFF")
    expect(page.locator("#hubvartxt")).to_contain_text("Size: 56 KiB, 14 sectors")
    expect(page.locator("#hubvartxt")).to_contain_text("Overwrites: nothing (reviewed free space)")
    expect(page.locator("#hubvartxt")).not_to_contain_text("AMB-1")  # next_to is a neighbour, not the impact
    page.select_option("#hubvar", "unpacked")
    expect(page.locator("#hubvartxt")).to_contain_text("Range: 0xBD000-0xDBFFF")
    expect(page.locator("#check")).to_be_disabled()
    page.check("#hubread")
    expect(page.locator("#check")).to_be_enabled()
    page.uncheck("#hubread")
    expect(page.locator("#check")).to_be_disabled()
    page.check("#hubread")
    page.click("#check")
    expect(page.locator("#range")).to_contain_text("0x4000 to 0x93000", timeout=DEADLINE)
    page.click("#apply")
    done = "Done. All 143 sectors written" if write else "Dry run done. 143 of 143 sectors would be rewritten"
    expect(page.locator("#status")).to_contain_text(done, timeout=DEADLINE)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    flash = page.request.get(url.split("#")[0] + "flash").body() if write else None
    if write:
        window = PACKAGES["good"][0x4414:0x4414 + 143 * 4096]
        assert len(flash) == 1 << 20
        assert flash[0x4000:0x93000] == window, "flash window differs from the package"
        assert set(flash[:0x4000]) == {0xA5} and set(flash[0x93000:]) == {0xA5}, "bytes outside the window changed"

    # One catalog read per day: a reload reuses the cached FM-1 list.
    page.reload()
    page.click("#hubload")
    expect(page.locator("#hubmsg")).to_contain_text("6 FM-1 firmwares", timeout=DEADLINE)
    assert hub.catalog_reads == 1, hub.catalog_reads
    assert not hub.stray and not errors, (hub.stray, errors)
    context.close()


def offline(browser, url):
    """No Hub reachable: the file picker still works, behind the built-in notices."""
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    page = context.new_page()
    Hub(page, down=True)
    page.goto(url)
    page.click("#hubload")
    expect(page.locator("#hubmsg")).to_contain_text("could not be reached", timeout=DEADLINE)
    page.set_input_files("#file", dict(name="x.fwsc", buffer=PACKAGES["good"], mimeType="application/octet-stream"))
    # No placement list: the built-in copy of the four notices guards the manual path.
    expect(page.locator("#hubconf")).to_be_visible()
    for k in ("occupies", "overwrites", "risk", "reinstall"):
        assert page.inner_text("#hub" + k) == PLACE["notices"][k], k
    expect(page.locator("#check")).to_be_disabled()
    page.check("#hubread")
    page.click("#check")
    expect(page.locator("#range")).to_contain_text("0x4000 to 0x93000", timeout=DEADLINE)
    context.close()


def main():
    Path("scratch").mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, headless=True, args=["--disable-background-networking"])
        for mode in ("dry", "write"):
            with host(mode, hub_page.hub_page(mode == "write")) as url:
                scenario(browser, url, mode)
                if mode == "dry":
                    offline(browser, url)
                print("hub picker ok:", mode)
        browser.close()


if __name__ == "__main__":
    main()
