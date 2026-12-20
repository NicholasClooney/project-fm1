# SPDX-License-Identifier: MIT
"""Headless phone viewport with a dropped sector acknowledgement."""
import os

from playwright.sync_api import sync_playwright, expect

from http_tests import fixture, server


with server() as url, sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get(
        "CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        headless=True, args=["--disable-background-networking"])
    page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url)
    data = fixture.package()
    status = page.get_by_role("status")

    def select(body):
        page.set_input_files("#file", dict(name="mock.fwsc", buffer=body,
                                           mimeType="application/octet-stream"))
        page.click("#check")

    select(b"bad")
    expect(status).to_contain_text("Request failed")
    expect(page.locator("#apply")).to_be_hidden()
    select(data)
    expect(page.locator("#range")).to_contain_text("0x4000")
    expect(page.locator("#bar")).to_be_hidden()

    def drop_ack(route):
        response = route.fetch()
        assert response.ok
        route.abort()

    page.route("**/sector/*/1", drop_ack, times=1)
    page.click("#apply")
    expect(status).to_contain_text("Request failed")
    expect(page.locator("#bar")).to_have_js_property("value", 1)
    page.click("#check")
    page.click("#apply")
    expect(status).to_contain_text("Simulation complete", timeout=60000)
    assert page.evaluate("innerWidth === 390 && document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    print(status.inner_text())
    browser.close()
