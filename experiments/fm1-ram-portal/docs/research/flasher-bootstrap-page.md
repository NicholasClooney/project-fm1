# Flasher bootstrap page (M82)

Summary: a tiny device page that loads the full UI from GitHub Pages with a pinned SHA-256 works in a browser and saves **2,632 B** (dry) and **2,688 B** (write) of APP1, or **1,155 B** and **1,163 B** once the whole app is packed with Upkr. That is 2.7% raw and 2.1% packed. It makes the flasher need internet on the phone, so the verdict is **possible, not worth it for v1**. It is kept as an option build; the default build is unchanged. Nothing ran on a device.

## Measured (PI32v2 LLVM 23.1.8-1, Rust 1.100.1-1)

| | Dry | Write |
|---|---:|---:|
| Full page embedded (default) | 3,271 B | 3,330 B |
| Bootstrap page (with the real default URL) | 636 B | 640 B |
| UI bundle (hosted, not on the device) | 3,190 B | 3,249 B |
| APP1, default | 98,464 | 94,312 |
| APP1, bootstrap | 95,832 | 91,624 |
| Saved | 2,632 | 2,688 |
| Packed (Upkr + stub), default | 54,585 | 54,619 |
| Packed, bootstrap | 53,430 | 53,456 |
| Saved packed | 1,155 | 1,163 |

Both default builds reproduce byte for byte (dry `183eb92c...e1afde`, write `008b5c4b...05fd48f`, equal to `scratch/m79-final`). The page is only 3.3 KB of the app, so even a zero-byte device page could not save more than that; the bootstrap itself costs about 0.6 KB because it carries the URL (70 B), the pin (44 B) and the CSP. `page-gz` (M80) saves 1,680 B raw with no dependency, and packing already compresses the page, which is why the packed saving is under half the raw one. The flasher page is the wrong place to look for bytes: the radio tables, `App::run` and the fonts are the bulk ([size cuts](wifi-flasher-size.md)).

## How it works

`wifi/m79-flasher/bootstrap/bundle.py` splits the page `page.page(write)` builds into a title, its markup (style and body) and its one script. The bundle is the script plus two lines that set the title and the body. The device page is a classic `<script src=URL integrity="sha256-..." crossorigin=anonymous>`, plain loading text, and a meta CSP `script-src URL`. The bundle is per mode (it holds `const WRITE=...`), so the pin names one mode, and the existing check that a reply's `dry` equals the page's mode still holds. It wraps whatever page the build produces; it fails loudly if the page stops being "markup, then one trailing script".

```sh
python3 -B wifi/m79-flasher/bootstrap/build_bootstrap.py [--write] [--url URL]   # scratch/m82-bootstrap/<mode>/{flasher.app,index.html,ui.js}
python3 -B wifi/m79-flasher/bootstrap/test_bundle.py                               # offline checks
uv run --no-project --with playwright python3 -B wifi/m79-flasher/bootstrap/test_browser.py
```

Publish `ui.js` at the URL, byte for byte, before using the app. Any change to the UI means a new app (the pin is inside it) and so a new MB pin: the usual reason to host a UI separately, updating it without a device build, does not apply.

## Feasibility

- **Internet on the phone.** The flasher joins the user's Wi-Fi as a station (config record or typing), so the phone on the same router normally has internet. It fails on a router with no uplink, a captive portal, or a guest network that blocks GitHub. This is a new failure mode for a tool that is otherwise LAN-only.
- **Mixed content.** An `http` device page may load an `https` script. The blocked direction is an `https` page calling the `http` device, so the UI must run as a script inside the device-origin page, never be navigated to. The bundle's `fetch('/check')` stays same-origin.
- **CORS and SRI.** A cross-origin script with `integrity` needs `crossorigin=anonymous` and an `Access-Control-Allow-Origin` header. GitHub Pages sends `access-control-allow-origin: *` (checked with one `HEAD`). Without the header the script is blocked.
- **Pin and CSP.** One changed byte, or a missing bundle, leaves the loading text: the browser refuses the script and nothing is sent to the device (tested). The CSP lets only that one URL run, so no inline or injected script. A hijacked Pages account cannot run its own UI on a flash-writing page, because the device holds the pin.
- **Offline fallback.** Only a message ("this phone needs internet, check the connection and reload"), shown as the page's initial text so it needs no script. A real fallback would be the embedded page, which cancels the saving. Browser caching does not help: each phone sees a different device IP and `no-store`.
- **Hosting.** The URL must stay live and unchanged for as long as a flasher build is in use. Use a hash or version in the path, never `latest`.
- **Other.** Chrome's HTTPS-first mode only affects the device page itself, as it does today. Private Network Access applies to requests the device page makes to a private address from a public page, which is not this case. Not tested on a phone or Safari.

## Tests

`test_bundle.py` checks the pin equals the bundle's SHA-256, the mode is inside the bundle, the CSP and `crossorigin` are present, the bad-URL and two-script cases are refused, and the page is under 700 B. `test_browser.py` runs headless Chrome against the phase3 host with GitHub Pages mocked by a route handler: any host except the device and the one bundle URL is aborted, so no live network is used. It covers dry end to end, a write bundle against a dry device (refused), a write bundle against a write reply, a tampered bundle, no internet, and a CSP-blocked second script. Not testable that way: a missing CORS header (Playwright adds it to fulfilled replies), so only the `crossorigin` attribute is asserted. Not covered: a real device, a phone, Safari, and the real GitHub Pages response.

## Verdict

Works, small, and it can be an option, but a 2.1% to 2.7% saving does not pay for needing internet and a hosted file that must never move. Do not adopt it for v1. Reconsider only if the page grows large (for example the Hub catalog picker, which Worker A is adding) and the page, not the radio code, becomes the largest piece; even then compare with `page-gz` and with packing first.
