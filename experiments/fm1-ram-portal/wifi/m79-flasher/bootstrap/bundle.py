"""Split the flasher page into a tiny device page and a UI bundle (script) with a pinned hash.

The device serves the bootstrap, a few hundred bytes. It loads the bundle as a classic script
with Subresource Integrity, so the page stays on the device origin (plain http, same-origin
POSTs to /check and /sector) and only the script travels from an https host. The bundle is
per mode (dry or write): the pin names exactly one of them.
"""
import base64
import hashlib
import json
import re

PAGE = re.compile(r"(?s)\A(?P<head>.*?)<title>(?P<title>.*?)</title>\n(?P<markup>.*?)<script>\n(?P<code>.*)</script>\n</html>\n?\Z")

LOADING = ("Loading the flasher page from the web. This phone needs internet. "
           "If this stays, check the connection and reload.")


def sri(data):
    return "sha256-" + base64.b64encode(hashlib.sha256(data).digest()).decode()


def split(page_html):
    """The page's title, its markup (style and body) and its one script."""
    m = PAGE.match(page_html)
    if not m or "<script" in m["markup"] or "<script" in m["code"]:
        raise ValueError("flasher page does not have the expected shape (one trailing script)")
    return m["title"], m["markup"], m["code"]


def make(page_html, ui_url):
    """(bootstrap html, ui bundle bytes) for a page built by page.page()."""
    title, markup, code = split(page_html)
    if "\n" in ui_url or '"' in ui_url or not ui_url.startswith("https://"):
        raise ValueError("the bundle URL must be a plain https URL")
    bundle = (f"document.title={json.dumps(title, ensure_ascii=False)}\n"
              f"document.body.innerHTML={json.dumps(markup, ensure_ascii=False)}\n"
              f"{code}\n").encode()
    boot = (f'<!doctype html><meta charset=utf-8>'
            f'<meta name=viewport content="width=device-width,initial-scale=1">'
            f'<title>{title}</title>'
            f'<meta http-equiv=Content-Security-Policy content="script-src {ui_url}">'
            f'<body style="background:#15242b;color:#f6faf9;font:17px system-ui;padding:22px">'
            f'<p>{LOADING}'
            f'<script src="{ui_url}" integrity="{sri(bundle)}" crossorigin=anonymous></script>\n')
    return boot, bundle
