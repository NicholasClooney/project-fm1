# fm1-base wireless-update entry (M83)

Summary: a "wireless update" menu entry in an fm1-base firmware that hands off to our RAM flasher is cheap if the flasher brings its own Wi-Fi and fm1-base only supplies a trigger, a way to get the flasher image into RAM, and a warm handoff: about **2 KB of flash and about 20 B of RAM** in the host (core measured at 1,260 B, teardown 180 B measured, handoff glue estimated). Using fm1-base's own Wi-Fi stack to receive the flasher costs **+20,884 B flash and +3,980 B RAM** on Sleep 3 (+20,660 B / +4,028 B on the `ble_own` template, all measured), buys only a UDP path (no TCP, so no browser can send it), and does not remove the handoff problem. The hard part is not size: it is the **handoff**. fm1-base has no radio teardown for its own stack, and three of its guards fault on a jump into RAM. The first device pass has to settle that. Nothing here ran on a device; no flashing; nothing was pushed to or asked of upstream fm1-base.

Tools and scripts: [wifi/m83-fm1base-entry](../../wifi/m83-fm1base-entry/README.md). Toolchain: pi32v2-llvm 23.1.8-1 (open toolchain mode of fm1-base's `tools/build.py`, which fm1-base documents for `ble_stack = "own"`), no container, no JieLi libraries. Sources: the Sleep 3 snapshot (equal to fm1-base `3a13209` per [tidepool-import](../development/tidepool-import.md)). Upstream HEAD `290bd39` was not fetched or compared (no network use), so differences are unchecked.

## Measured and estimated

Each row is a real build (`.elf` sizes from `tools/build.py`; the package step fails on purpose, no package exists). "Image" is the app's flash image, "RAM" is `.data+.bss`. Sleep 3 uses `ram_layout = "packed"` with a 333,224 B pool.

| Build | Image B | Δ flash | RAM B | Δ RAM | Free SRAM | Kind |
|---|---:|---:|---:|---:|---:|---|
| Sleep 3 as is (own BLE, A2DP) | 287,532 | | 93,344 | | 44,728 | measured |
| + `wifi_stack = "own"` (needs an `OBJ_WIFI` store object) | 306,724 | +19,192 | 97,308 | +3,964 | 40,764 | measured |
| + `wifi_ap` on top of that | 314,232 | +26,700 | 97,308 | +3,964 | n/a | measured |
| + the entry prototype (UDP glue, receiver, SHA-256, handoff sketch) | 308,416 | **+20,884** | 97,324 | **+3,980** | 40,748 | measured |
| + `plat_restart` (the platform's own teardown before a reboot) | 308,596 | +180 over the entry | 97,324 | 0 | | measured |
| Template `examples/ble_own` | 178,768 | | 61,560 | | | measured |
| + own Wi-Fi | 197,740 | +18,972 | 65,556 | +3,996 | | measured |
| + the entry prototype | 199,428 | **+20,660** | 65,588 | **+4,028** | | measured |
| Receiver core alone (`m83_entry.c`, no radio), `-Os` / `-O2` | 1,260 / 1,898 | | 16 / 14 | | | measured |
| Entry without fm1-base Wi-Fi (core + trigger + a SysEx or USB-MIDI feed of about 0.3 to 0.6 KB + handoff) | about 2,000 | | about 20 | | | **estimated** |
| Handoff additions beyond `plat_restart` (IRQ and guard teardown, radio power, vector reset) | 300 to 600 | | 0 | | | **estimated** |
| `examples/wifi` (JieLi's stack) with and without | not built | | | | | the open toolchain cannot link JieLi's Wi-Fi libraries; the own stack is the comparison |

The own stack was linked although the app never calls it (the Wi-Fi poll sits in the main loop), so the +19 KB is the price of having it on. Sleep 3's flash slot is 581,564 B (`app_slot`), so every row fits it with 270 KB to spare. RAM is the real limit: the flasher needs `[0x01C30000, 0x01C73810)` = 276,496 B (write build `.text` 94,304 + `.bss` 164,784 + stacks 17,408), the host leaves 40,748 B free.

## Option comparison

| | (a) fm1-base Wi-Fi receives the flasher | (b) trigger and receive path only, flasher brings its own Wi-Fi | (c) flasher reuses fm1-base's Wi-Fi |
|---|---|---|---|
| Added to host | +20.9 KB flash, +4.0 KB RAM (measured) | about 2 KB flash, about 20 B RAM (core measured, glue estimated) | same as (a) |
| Sender | a UDP tool on a computer. fm1-base has no TCP or HTTP, so a phone browser cannot do it | any transport the host already has: USB-MIDI SysEx (`ota.c` style frames), BLE SysEx stream (Sleep 3 has the own BLE stack) | same as (a) |
| Credentials | typing UI or kept networks (fm1-base keeps only the WPA2 key, never the password) | the flasher uses its own config record or typing, as today | the flasher would need fm1-base's table |
| Verdict | works on paper, costs the most, still needs the handoff | **cheapest viable** | no: M80 puts the flasher's own Wi-Fi at about 11.5 KB plus about 19.6 KB radio tables, but it also needs TCP and HTTP that fm1-base lacks, and calls into the host at addresses that change every build. Saves little, breaks standalone use |

Where it would load: the flasher is linked for `0x01C30000` (the slot MB loads into, slot end `0x01C7F000`). In Sleep 3 that range lies inside the audio pool (`0x01C17BA0` to `0x01C69148`) plus 42,696 B of free tail, below `.noinit` at `0x01C7C000` and the stacks at `0x01C74000` to `0x01C7C000`. So a running Sleep 3 can **not** keep playing: the pool must be released, which means silence. Free SRAM alone (40,748 B) fits neither the raw image (94,312 B) nor the packed one (54.6 KB). The template, with 265,080 B of pool free (344,064 B region, 78,984 B used), is closer but still short of 276,496 B; the exact placement was not checked.

## The handoff in fm1-base (warm, the app exits fully)

What fm1-base already has: `app_update_begin` (the app stops cleanly, up to 300 ms), `app_panic`, `fm1_audio_stop`, `usb_detach` and `fm1_usb_off`, `sd_bus_release`, `fm1_clock_restore` (stock clock, as the update does), `fm1_cpu1_stop`, `fm1_wdt_stop`, `fm1_irq_off`. Its own `plat_restart` runs most of that before a reboot and costs 180 B. What it lacks is below. The flasher expects what M-Bootloader gives it (SPEC 11.8 as our notes quote it): IRQs and watchdog off, LSB 60 MHz, synced, called at byte zero.

Quiesce, in order:

1. App: `app_update_begin` loop, then `app_panic`. Stop MIDI out and sequencers.
2. Audio: `fm1_audio_stop` (ALNK0 DMA, IRQ 11). The pool is released only after this, because the image lands in it.
3. USB and SD: detach USB, release the SD bus.
4. **Radio (missing in fm1-base)**: BLE and Wi-Fi share the radio. IRQs to detach: `BREDR`, `BT_SLOT`, `BLE_EVENT`, `BLE_RX` (and Wi-Fi's frame DMA, RX and TX, at `0x30000` + register offset). Power the RF paths down (`FM1_WL_EN` at `0x14000`: bit 0 BT, bit 1 Wi-Fi). `radio_clean_exit` only clears a log flag; `fm1_ble_link_stop` ends one link. Nothing proves that powering down returns the radio to the cold state the flasher's `Rf::exec` replay assumes. **Unproven, blocking.**
5. Second core: `fm1_cpu1_stop`.
6. Timers and IRQs: TIMER5 (IRQ 63, ISR), SPI1, SPI2, UART1, SARADC (knobs). Mask all `ICFG`, clear `IPND` and `ILAT`, then point every vector in the table at `0x01C7FE00` to a RAM stub. The default stubs live in XIP flash: a stray IRQ during an erase would fetch from busy flash. Then `cli`.
7. **Guards (they fault the jump)**: `fm1_guard_enable` arms a stack window (`[_ustack_lo, _sstack_top]`, so the flasher's stack in its slot violates it), CPU0 write limits (the two guard bands at `0x01C74000` and `0x01C7A000`, and `0x01C7FD50` up), bus-invalid traps, and a **PC limit** (fetch outside the XIP text raises exception 1). Jumping to `0x01C30000` hits the PC limit at once. All four have to be switched off (`EMU_CON`, `C0_WR_LIMIT_EN`, `PC_LIMIT*`, `DBG_EN`; they need the `DBG_WR_EN` unlock) before the jump. fm1-base only has helpers to extend or lock them.
8. Watchdog: `fm1_wdt_stop` (the host arms 8 s) or the flasher feeds it.
9. Clock: `fm1_clock_restore`, then LSB at 60 MHz as MB leaves it.
10. Copy or unpack the flasher to `0x01C30000`, check the pinned SHA-256 over RAM, jump to byte zero.

State the flasher must not inherit:

- Live vectors and IRQ enables, pending flags. Radio state and any DMA still pointed at host RAM. USB attached state. The host's guard windows and the stack limit. The watchdog. The host's data and `.bss` below `0x01C30000` (the flasher's DMA window `[0x01C16800, 0x01C20000)` overlaps the host's live `.bss`, so nothing of the host may run after the flasher starts) and `.noinit` at `0x01C7C000` (the crash record: the flasher slot ends at `0x01C7F000`, its `.bss` at `0x01C73810`, so it does not reach it).
- XIP cache lines of the app. The flasher erases and writes flash `[0x4000, 0x93000)`; the host's code is XIP and gone after the first erase, so there is no way back, which is why the host must "exit fully".
- Credentials and session key. fm1-base keeps the WPA2 key from the password, not the password. The flasher takes SSID and password (`config.rs`) and makes its own session key. A handoff block with SSID, key or password and a flag would need a small input mode in the flasher. Put the block just under the slot end, e.g. below `0x01C7F000`, and never inside `0x01C7FD50` upward, which the host guards.

## Where the flasher comes from (warm handoff, three sources)

Flash costs use the M80 numbers: write build 94,312 B raw, 54,619 B packed with the 372 B stub (not device-tested), plus the receiver core 1,260 B if it is sent in.

| Source | Flash cost in the host | Copy path | If the app write fails (power cut mid-sector) | Flasher updates |
|---|---|---|---|---|
| Bundled in the app image | 54.6 KB packed (94.3 KB raw) of the slot, inside the region the flasher rewrites; Sleep 3 has 270 KB of room | read-only copy or unpack from XIP to RAM at the handoff; about 0.4 KB for the stub; pin SHA-256 | **No flasher left and no app**: both were in the region being written. Recovery is USB (M-Flasher or ROM update mode). A Wi-Fi drop alone is fine: the flasher runs from RAM and the page can resend | with the next firmware, which must carry it |
| Firmware-declared reserved flash range | 57,344 B (14 sectors, packed) or 126,976 B plus config sector (as M79's `[0xB9000, 0xD9000)`), outside the app region, in the `placements.json` sense; plus about 1.3 KB (copy and hash) | copy slot to RAM, check the pin | The slot survives, but the host app is half written and cannot show the entry. It only helps with an MB entry (the patched MB menu, a loader change) or a second USB step | an installer writes the slot (M81 USB MIDI path); nothing else touches it; 6 of 9 firmware snapshots clash with `[0xB9000, 0xC9000)` per [layout review](layout-review.md) |
| Sent into RAM each time over USB MIDI (or BLE SysEx) | **0 B reserved**; receiver core 1,260 B plus a feed (about 0.3 to 0.6 KB) | the host receives into `0x01C30000` while silent, checks the pin, hands off | nothing on the device to lose; M-Bootloader's `run-ram` over USB works after a dead app, so this is the only source that recovers without extra tooling | with the sender tool, any time |

USB MIDI needs a cable at that moment (and BLE SysEx is a BLE transfer of about 55 to 94 KB at unmeasured speed), so the "wireless" part starts after the flasher is up. The Wi-Fi transfer of the firmware itself stays wireless in all three.

## Bring your own transport (host's stack feeds our core)

Hook interface in the style of `ota.c`: `wire_send`, `frame_get`, `frame_done`, `now_ms`, `idle`. The prototype's `m83_rx` is already that shape (one datagram in, one ACK out); no stack ships with it. The constraint is real: while the app region is written, XIP is off and the host's flash code cannot run. Two ways:

| | Size | Staging need |
|---|---|---|
| Stack runs from RAM during the write | the host's whole stack would have to be RAM code; fm1-base's `.ram_text` is 3,840 B and calls nothing by design | none, but not available |
| Host downloads into a flash staging area, then a tiny RAM-only writer of ours copies it | writer **estimated 3 to 5 KB** (fm1-base's whole RAM flash driver is 3,840 B measured; M80's flasher logic about 3 KB; the host's write policy refuses the app region, so the writer needs its own driver or a policy window); plus 372 B for an Upkr stub if staging is compressed | see below |

Staging against the free flash on Sleep 3 (the gap `[0xB9000, 0xDC000)` = 143,360 B, unclaimed by Tidepool but inside the stock VM range, and wiped by the stock "WIPE USER DATA", so unverified):

| Content | Size B | Fits 143,360 B |
|---|---:|---|
| Full app region `[0x4000, 0x93000)` | 585,728 | no |
| Sleep 3 image, raw | 287,532 | no |
| Sleep 3 image, zlib 9 / LZMA 9e (measured on `tidepool.bin`) | 163,914 / 144,768 | no (LZMA misses by 1,408 B) |
| Diff-only sectors | depends on the two versions | unknown; worst case equals the full image |

So staging works only for diffs or small firmwares. A direct stream (our flasher today) needs no staging and is the reason the flasher is a RAM app.

## Security

- Who may trigger: only a user who chose the entry on the panel. The prototype listens 120 s, shows a 4-digit code that BEGIN must repeat, and stays silent otherwise. The code is not a secret against a hostile LAN, only against a stray sender.
- What may run: only the image whose length and SHA-256 are pinned in the firmware (`m83_pin_*`), as MB pins `PIN_LEN` and `PIN_SHA256`. A new flasher needs a new firmware build. The flasher then asks for its own session key before it writes anything.
- Not covered: signatures (Ed25519 would cost several KB), replay, and a hostile LAN reading the traffic (WPA2 only).

## Host test

`wifi/m83-fm1base-entry/entry/run_host_test.sh` passes: SHA-256 known answers, a wrong code and a wrong length refused, an in-order transfer of 211 chunks through 30% loss, duplicates and reordering, a flipped byte refused, the window closing. It does not test the radio, the handoff or any device behaviour.

## A stable plugin contract (what the measurements say it needs)

- **Entry call**: one function, `fm1w_entry(const struct fm1w_host *)`, or one `fm1.toml` flag in fm1-base that adds the menu entry and the handoff. It never returns.
- **RAM the host frees**: `[0x01C30000, 0x01C73810)` for the write build (276,496 B), declared as part of the contract so a host can check it at build time against its own map (the entry prototype can do that from the linker symbols). Nothing of the host may run afterwards.
- **Quiesce list** from the handoff section above, owned by the host: audio, USB, radio, IRQs, guards, watchdog, clock. The host build proves it did each (a checklist the flasher can read).
- **Credentials and session key**: a small block at a fixed address under `0x01C7F000` with magic, version, SSID, password or WPA2 key, an optional session key, flags. Optional; the flasher falls back to its config record or typing.
- **Versioning**: a contract version (u16) in the block and in the entry call; the pin (length, SHA-256) per flasher build; `placements.json` for the slot. A flasher change that moves the RAM range or the block breaks hosts, so it bumps the version.

## Candidate bases and rough effort (estimates, none built)

| Base | What it gives | Rough effort |
|---|---|---|
| fm1-base (own BLE and Wi-Fi stacks, USB-MIDI, hooks) | menu entry, SysEx feed, most teardown calls exist | smallest: radio teardown, guard switch-off and the handoff block; a `fm1.toml` flag fits |
| Tidepool and other firmwares built on fm1-base | inherit the flag, pool must be released | near zero per firmware once the flag exists; each needs the app-side silence and a menu line |
| felucca-bsp (the layer under fm1-base) | flash driver, IRQ, guards | a library with the same quiesce; no UI, so the host adds the trigger |
| fm1-radio (Wi-Fi, JieLi stack), fm1-ctl, PERF-1, Optimist (source of the own Wi-Fi) | other firmwares with their own loops | medium each: no common handoff, JieLi's stack has TCP but its radio teardown is another unknown |
| Stock M-VAVE firmware with M-Bootloader | MB already loads RAM apps (`run-ram`, the patched menu in `wifi/m79-mb-wifi-menu`) | already works with the M79 path; a loader change |

## Not done, to decide on a device later

The radio teardown, the guard switch-off and the jump are the first tests (RAM only, nothing flashed). Run them with the flasher in dry mode. Throughput over BLE SysEx or USB MIDI of a 55 to 94 KB image was not measured. The staging gap, upstream `290bd39`, and the template's exact free RAM are unchecked.
