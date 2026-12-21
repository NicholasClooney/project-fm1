# Firmware Hub picker (M82 worker A)

Summary: a second flasher page, built with `build.py --hub`, that lists FM-1 firmware from the Firmware Hub with our compatibility verdict, downloads the chosen `.fwsc` in the phone's browser, checks it there, then asks for a required confirmation and sends it through the existing `/check` and `/sector` protocol. The default page and the device code are unchanged (the default app is byte-identical: dry `183eb92c...`, write `008b5c4b...`). The manual file picker stays, and is the offline path. Never run on hardware.

## Flow

1. **Choose from the Firmware Hub** fetches `https://thefirmwarehub.com/catalog.json` (CORS `*`, about 1.5 MB) and our compatibility list. The page is plain `http://` on a LAN address; fetching `https://` from it is allowed, the reverse is not.
2. The list holds entries whose `devices` include `m-vave-fm-1`, with a `fw/...fwsc` package and not `linkOnly`. Each gets a status; the list is sorted supported, unverified, unsupported. The catalog's FM-1 part is cached in `localStorage` for 24 hours: the Hub asks clients to read the catalog at most once a day.
3. **Download and analyse** is disabled for `unsupported`. It downloads `https://thefirmwarehub.com/<pkg>` (about 600 KB), requires the catalog's `size` and `sha256`, then runs the same checks as `engine.rs` (below). A failure shows "Not sent: <reason>" and nothing is sent.
4. A passing package waits for the confirmation below, then becomes the page's current file. **Check package** and **Confirm** are the old flow: `POST /check` with the whole file, then one `POST /sector/{id}/{n}` per sector. The device repeats every check, so the browser analysis is advisory and cannot widen what is written. A file chosen with the picker replaces a Hub package, unanalysed in the browser, as before.

The page shows "Firmware list: The Firmware Hub – https://thefirmwarehub.com" as a link (the catalog's CC-BY-4.0 attribution) and links each maker's repository. Hub text only goes into `textContent`.

`crypto.subtle` does not exist on an `http://` LAN page, so `hub_core.js` carries its own SHA-256.

## Browser checks (`hub_core.js`)

Ported rule for rule from `engine.rs` (the container layout in `tools/fwsc.py` is the same): file at least `0x414 + 0x93000` long; identity `FM-1_` plus 1 to 6 digits then sentinels in the 20-block prefix; header CRC and file-list CRC; one or two members; head tail all zero or `4, 0x200, "AC791N"`; `flash.bin` raw at `0x400`, length `0x93000`; optional `ota.bin` (type `0x64`, directly after, at most 128 KiB, 32 B allocation) checked for bounds and CRC-16 only; image length equals the file minus 20 B; padding `0x00` or `0xFF`; `flash.bin` CRC-16. The write window `[0x4000, 0x93000)` is 143 sectors; `ota.bin` is never written. Per-sector CRC-32 is device-only.

## Placement list (M81's `placements.json`, schema 1)

The page reads M81's `recovery/hub/report/placements.json` (305 KB) from raw GitHub on `main`; the URL is the single constant `COMPAT_URL` in `hub_page.py`. Shape: `{schema, generated, catalog, sizes, notices:{occupies,overwrites,risk,reinstall}, versions:[{sha256, name, version, reviewed, packed:{status, slot, sectors, kib, range, overwrites, next_to, reason}, unpacked:{...}}]}`. `packed` and `unpacked` are the two flasher variants (self-extracting 56 KiB, plain 124 KiB). Our own earlier schema is gone.

**Matching.** By the package `sha256` (the catalog's, which the download is checked against). Not by id or version.

**Mapping to a verdict.**

| placements.json | Page verdict | Effect |
|---|---|---|
| a variant has `status: "ok"` | supported | downloadable |
| every variant `unsupported` with a reason starting `needs review` | unverified | downloadable, the notice warns it is not verified and shows no slot |
| `unsupported` with any other reason (for example no free run) | unsupported | blocked, the reason is shown |
| no entry for the hash, the file fails to load, another `schema`, or no `notices` | unverified | with no usable file the download is blocked (no notice text to show) |

"Needs review" is mapped to unverified, not unsupported, because nothing says the firmware is bad, only that nobody has read its write map. This follows the [support policy](../decisions/2026-12-20-wifi-v1-support.md): nothing reads as supported without a reviewed slot.

**Required confirmation (both paths).** Check package stays locked until the user ticks "I have read this", and any change of selection or file hides the step and locks it again.
- *Hub package* (after the browser checks pass): the four `notices` (`occupies`, `overwrites`, `risk`, `reinstall`) verbatim, a variant selector (only variants with status `ok`) and, for the chosen variant, size (`kib`, `sectors`), `range` and `overwrites` verbatim. The impact line is the variant's `overwrites` (what is actually erased); until M81's rename an older file's `affects` is read instead. `next_to` (the neighbouring data) is not shown. An unverified package says no placement is reviewed and carries a warning.
- *File from the picker*: the same four notices, no per-version numbers (no placement is matched). The text is the loaded `placements.json` notices; if that file is unavailable (offline) a built-in copy in `hub_ui.js` (`HUB_NOTICES`, M81's notices at `m81-placement` `1dde89c`) is used, so a manual flash is never unguarded. The built-in copy can drift from M81's text; the loaded file wins.

## Tests

```sh
python3 -B wifi/m79-flasher/check.py     # includes hub_page.py syntax and node wifi/m79-flasher/test_hub_core.js
uv run --no-project --with playwright python3 -B wifi/m79-flasher/hub_browser.py   # headless Chrome, mocked Hub
```

`test_hub_placements.js` runs the verdict mapping over the committed real `recovery/hub/report/placements.json` (shape, notices, per-variant fields) and fails if the built-in offline notices drift from its `notices`. The page shows no keep results, so M81's `kept:2` / `0xBD000` note needs nothing here. `test_hub_core.js` runs the port on 24 `fixture_real.py` packages (2 accepted, 22 refused as `tests.rs` expects) and SHA-256 on random inputs against Node's. `hub_browser.py` (fixture `hub_placements_fixture.json`: M81's notices and three real entries plus one copy on the old `affects` name, re-keyed to mock package hashes) builds `hub_host.rs`, which is the flasher's real receiver, guard and engine on a 1 MiB RAM flash (dry and write), serves the Hub page, and answers `catalog.json`, the compatibility list and the packages from mocks (every other off-host request is refused and fails the test; no live Hub). It covers list order and filter, the unsupported block, the unverified path, the confirmation text verbatim and its lock on both paths (the manual path with loaded notices and with the built-in copy), the `affects` fallback, a wrong hash, a bad package, a whole dry run and a whole write checked byte for byte (window equals the package, 0xA5 elsewhere), the one-read-a-day cache, and the offline fallback. One manual fetch of the live catalog and one package header was used to read the schema; the catalog is not committed.

## Size

Measured with the PI32v2 toolchain (LLVM 23.1.8-1, Rust 1.100.1-1): the hub page adds 13,552 B (dry and write). Dry `flasher-dry-hub.app` 112,016 B, write `flasher-write-hub.app` 107,864 B, both inside the 126,976 B slot (14,960 B and 19,112 B spare). Default dry and write apps are byte-identical to before. Not run on a device. The page lives in the app image, so a slot-size change must count it.

## Limits

- The verdicts and the confirmation are advisory page text. The device accepts any package the engine accepts; `unsupported` is enforced only by this page.
- A fetch needs the phone to have internet while joined to the FM-1's Wi-Fi network; many phones drop such a network. Then the Hub message appears and the file picker (a file already on the phone) still works.
- Catalog `fw/` paths are assumed flat and `.fwsc`; other shapes are skipped.
