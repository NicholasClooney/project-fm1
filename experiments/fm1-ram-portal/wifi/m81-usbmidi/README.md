# M81 part C: USB MIDI reinstall of the Wi-Fi flasher

A phone over USB MIDI reinstalls the flasher when MB's self-check of the flasher slot fails, with no computer. Host-tested only (a simulated MB MIDI mode); no device, no flash writes.

## Flow

1. The phone page loads `placements.json` (schema 1, [fixture](fixtures/placements.example.json)) and the flasher build for the chosen variant.
2. `pickSlot(table, sha256, variant)` returns the slot for the installed firmware's package sha256. Unknown, unreviewed and `unsupported` entries throw a `PlacementError` with a message fit to show. Slots must be 4 KiB aligned inside `0x4000..0xFF000` and match the table's sector counts.
3. `buildRequest` makes a 16-byte request and `patchApp` writes it after the app's `FM1-REINSTALL-V1` tag, then recomputes the APP1 CRC-16. Same method as `wifi/phase2/launch.py` patching the Wi-Fi config.
4. `reinstall()` checks the unit answers 0x12 as MB and says it runs apps, then calls m-unbricker's `Unit.runApp` (MB v3.1 MIDI RUN, 0x25, served by `protocol.rs::run_app`/`load_app`). Nothing is sent if any earlier check fails. `protocol.rs` needed no change.
5. The flasher, now in RAM, reads the request and writes itself to the slot (part B).

## Request record (the contract for part B)

The app holds `FM1-REINSTALL-V1` once, followed by 16 zero bytes. Filled:

| at | len | |
|---|---|---|
| 0 | 4 | slot, flash byte address, little endian |
| 4 | 1 | sectors |
| 5 | 1 | variant, 0 unpacked, 1 packed |
| 6 | 2 | zero |
| 8 | 4 | CRC-32 (zlib) of the 16 tag bytes plus record bytes 0..8, little endian |
| 12 | 4 | zero |

All zero means no request: the app runs as a normal portal. The app must treat a bad CRC as no request, and must still refuse any write outside the slot it was given and inside the guard's own limits. **The tag must be findable in the file as built.** A packed (self-extracting) app has to keep the tag in its uncompressed stub; the packer must put the record there.

## Reuse by the M82 phone page

`placements.js` and `reinstall.js` are plain ES modules: no DOM, no Web MIDI, `unit` injected. Import them next to `m-unbricker/web/lib/protocol.js` (`Link`, `Unit`, `findPorts`).

## Tests

```sh
node --test wifi/m81-usbmidi/test/reinstall.test.mjs
```

Covers the table (slots, refusals, malformed tables), the record and the patched app, the whole flow against a simulated MB (`info`, 0x25, 0x30 reads, CRC of the loaded RAM image), and that nothing reaches 0x25 after a refusal.
