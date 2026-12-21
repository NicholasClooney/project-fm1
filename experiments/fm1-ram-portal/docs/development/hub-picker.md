# Firmware Hub picker (M82 worker A)

Summary: a second flasher page, built with `build.py --hub`, that lists FM-1 firmware from the Firmware Hub with our compatibility verdict, downloads the chosen `.fwsc` in the phone's browser, checks it there, then sends it through the existing `/check` and `/sector` protocol. The default page and the device code are unchanged (the default app is byte-identical: dry `183eb92c...`, write `008b5c4b...`). The manual file picker stays, and is the offline path. Never run on hardware.

## Flow

1. **Choose from the Firmware Hub** fetches `https://thefirmwarehub.com/catalog.json` (CORS `*`, about 1.5 MB) and our compatibility list. The page is plain `http://` on a LAN address; fetching `https://` from it is allowed, the reverse is not.
2. The list holds entries whose `devices` include `m-vave-fm-1`, with a `fw/...fwsc` package and not `linkOnly`. Each gets a status; the list is sorted supported, unverified, unsupported. The catalog's FM-1 part is cached in `localStorage` for 24 hours: the Hub asks clients to read the catalog at most once a day.
3. **Download and analyse** is disabled for `unsupported` and, for `unverified`, until the user ticks "Use it anyway". It downloads `https://thefirmwarehub.com/<pkg>` (about 600 KB), requires the catalog's `size` and `sha256`, then runs the same checks as `engine.rs` (below). A failure shows "Not sent: <reason>" and nothing is sent.
4. A passing package becomes the page's current file. **Check package** and **Confirm** are the old flow: `POST /check` with the whole file, then one `POST /sector/{id}/{n}` per sector. The device repeats every check, so the browser analysis is advisory and cannot widen what is written. A file chosen with the picker replaces a Hub package, unanalysed in the browser, as before.

The page shows "Firmware list: The Firmware Hub – https://thefirmwarehub.com" as a link (the catalog's CC-BY-4.0 attribution) and links each maker's repository. Hub text only goes into `textContent`.

`crypto.subtle` does not exist on an `http://` LAN page, so `hub_core.js` carries its own SHA-256.

## Browser checks (`hub_core.js`)

Ported rule for rule from `engine.rs` (the container layout in `tools/fwsc.py` is the same): file at least `0x414 + 0x93000` long; identity `FM-1_` plus 1 to 6 digits then sentinels in the 20-block prefix; header CRC and file-list CRC; one or two members; head tail all zero or `4, 0x200, "AC791N"`; `flash.bin` raw at `0x400`, length `0x93000`; optional `ota.bin` (type `0x64`, directly after, at most 128 KiB, 32 B allocation) checked for bounds and CRC-16 only; image length equals the file minus 20 B; padding `0x00` or `0xFF`; `flash.bin` CRC-16. The write window `[0x4000, 0x93000)` is 143 sectors; `ota.bin` is never written. Per-sector CRC-32 is device-only.

## Compatibility list (schema 1)

One small JSON file in a public repo, fetched by raw GitHub URL. The URL is the single constant `COMPAT_URL` in `hub_page.py` (currently a placeholder, to be settled with M81).

```json
{
  "schema": 1,
  "updated": "2026-12-21",
  "entries": [
    {"id": "zp12", "version": "3.0", "status": "supported", "note": "Validated on a device, 2026-12-30.", "sha256": "3e37b14b..."}
  ]
}
```

- `id` and `version` are the catalog's `id` and `version` strings; one entry per exact version.
- `status`: `supported`, `unverified` or `unsupported`. `note` is optional text for the user. `sha256` is optional: if present and different from the catalog's, the entry reads as `unverified` ("the package changed since it was checked").
- A version with no entry, a file that fails to load, or another `schema` all give `unverified` (no verdict), never `supported`. Only an explicit `unsupported` blocks the download. This follows the [support policy](../decisions/2026-12-20-wifi-v1-support.md): nothing is supported without a listed validation.
- Keep it small: a few dozen entries, under 10 KB.

## Tests

```sh
python3 -B wifi/m79-flasher/check.py     # includes hub_page.py syntax and node wifi/m79-flasher/test_hub_core.js
uv run --no-project --with playwright python3 -B wifi/m79-flasher/hub_browser.py   # headless Chrome, mocked Hub
```

`test_hub_core.js` runs the port on 24 `fixture_real.py` packages (2 accepted, 22 refused as `tests.rs` expects) and SHA-256 on random inputs against Node's. `hub_browser.py` builds `hub_host.rs`, which is the flasher's real receiver, guard and engine on a 1 MiB RAM flash (dry and write), serves the Hub page, and answers `catalog.json`, the compatibility list and the packages from mocks (every other off-host request is refused and fails the test; no live Hub). It covers list order and filter, the unsupported and unverified gates, a wrong hash, a bad package, a whole dry run and a whole write checked byte for byte (window equals the package, 0xA5 elsewhere), the one-read-a-day cache, and the offline fallback. One manual fetch of the live catalog and one package header was used to read the schema; the catalog is not committed.

## Size

Measured with the PI32v2 toolchain (LLVM 23.1.8-1, Rust 1.100.1-1): hub page adds 11,004 B. Dry `flasher-dry-hub.app` 109,468 B, write `flasher-write-hub.app` 105,316 B, both inside the 126,976 B slot (17,508 B and 21,660 B spare). Not run on a device. The page lives in the app image, so a slot-size change must count it.

## Limits

- The verdict list is advisory text. The device accepts any package the engine accepts; `unsupported` is enforced only by this page.
- A fetch needs the phone to have internet while joined to the FM-1's Wi-Fi network; many phones drop such a network. Then the Hub message appears and the file picker (a file already on the phone) still works.
- Catalog `fw/` paths are assumed flat and `.fwsc`; other shapes are skipped.
