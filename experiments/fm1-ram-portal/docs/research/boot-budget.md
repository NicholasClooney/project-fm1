# FM-1 boot budget

A minimal XIP boot fits. Adding the Sleep3 BLE MIDI receiver **exceeds flash by 9,395 B and private RAM by 15,648 B**, before any trusted APP1 transfer. This is an offline link and compression experiment. No image was installed or run. Display policy remains open.

## What was measured

Use the [v3.1 reference](../../../../docs/development/tidepool-wifi-loader.md). Count stage 0 plus stage 1 before packing (raw) or after the call filter and Upkr encoding including its 8-byte header (packed). The 16-byte BANKCB wrapper is outside the 16,112 B limit. All columns below are bytes. Savings are relative to the full local build unless stated. Positive room means space left.

| FM-1 build | Stage 0 | Raw | Raw saved | Packed | Packed saved | Room |
|---|---:|---:|---:|---:|---:|---:|
| Full local | 2720 | 18376 | +0 | 14558 | +0 | +1554 |
| Panel driver stub | 2720 | 17784 | +592 | 14178 | +380 | +1934 |
| Font lookup stub | 2720 | 18052 | +324 | 14303 | +255 | +1809 |
| All text rendering off | 2720 | 17456 | +920 | 13884 | +674 | +2228 |
| All screen output off | 2720 | 15356 | +3020 | 12559 | +1999 | +3553 |
| Menu redraw off | 2720 | 17536 | +840 | 14006 | +552 | +2106 |
| Menu replaced by ROM rescue | 2516 | 9400 | +8976 | 7749 | +6809 | +8363 |
| USB MIDI off | 2720 | 12716 | +5660 | 10236 | +4322 | +5876 |
| Staged update dispatch off | 2720 | 17172 | +1204 | 13671 | +887 | +2441 |
| MIDI install off | 2720 | 16732 | +1644 | 13349 | +1209 | +2763 |
| MIDI read/backup off | 2720 | 18044 | +332 | 14289 | +269 | +1823 |
| MIDI RUN off | 2720 | 17980 | +396 | 14281 | +277 | +1831 |
| SD off | 2720 | 16864 | +1512 | 13433 | +1125 | +2679 |
| Installer SFX off | 2720 | 18376 | +0 | 14558 | +0 | +1554 |
| SD and SFX off | 2720 | 16864 | +1512 | 13433 | +1125 | +2679 |

Rebuild every row independently. LTO, shared code, stage 0 imports, address changes and compression make savings non-additive. An invisible menu or stub is a measurement control only.

- In `rust/src/display.rs`, replace Display init with active=true, card::start and success, empty window/select, and consume the pixels with core::hint::black_box in dma. This keeps rendering. For font alone replace the glyph lookup with `&[ch;5]` (garbled). For text alone empty row. For all output empty public rect/line/text/progress and leave only card::start and success in public init. Keep SPI1 release. Shared SD probing remains linked, with no assurance of working SPI in stubs.
- In `boot.rs::menu` omit heading through CONTROLS before first_draw for redraw alone. Replacing menu entirely with rom_download also loses USB MIDI and SD launch. The updater still pulls in display and card probe. For USB alone remove MIDI_MODE item, AUTO setup, automatic and selected mode calls. For staged updates skip update_choice through update execution, keeping UART and menu reporting.
- In `midi_update/protocol.rs::run` separately cancel AskUpgrade, ignore 0x23/24 or remove 0x25. Only install removal drops write_sector among these three. RUN and read handlers inline. For SD disable card::start's probe, set card false and delete SD_CARD execution and its release condition. For SFX empty sfx.rs. Its cfg excludes both boot stages. Both SFX comparisons gave identical payloads. No sound generator found in these stages. SFX means self-extracting installer.
- Full stage1.map examples in bytes include menu 1776, update 952, Usb::poll 794, write_sector 250, Card::init 206, display::line 258, rect 116 and dma 40. GLYPHS is 225 initialized bytes, DISPLAY is 404 B of BSS. Font stub drops GLYPHS, driver stub retains it but drops panel DMA, screen-off drops both. USB removal drops Usb::poll and MIDI protocol, SD removal drops sdboot, staged removal drops boot::update. These symbol sizes exclude inlined dependencies.

## Minimal builds

Savings here use **A** as baseline. Negative savings show the cost of adding a feature.

| Build | Stage 0 | Raw | Raw saved | Packed | Packed saved | Room |
|---|---:|---:|---:|---:|---:|---:|
| A, no UI | 2500 | 5780 | +0 | 5052 | +0 | +11060 |
| A + red error strip | 2500 | 6384 | -604 | 5490 | -438 | +10622 |
| A + ERROR text | 2500 | 6948 | -1168 | 5936 | -884 | +10176 |
| B, PLAY receiver -Os | 2516 | 35108 | -29328 | 26109 | -21057 | -9997 |
| B, PLAY receiver -Oz | 2516 | 34552 | -28772 | 25507 | -20455 | -9395 |

A keeps stage 0 power, clocks, REC first, retained usb_update_mode reset into ROM and checked unpack. In boot_main keep BSS clear, consume but ignore bypass, restore board, initialize SPI, identify with aligned 256 B WORK and matching identify parameter, require 1 MiB, negotiate width, app_mount, hal_xip and every mapped file CRC. Keep §6.5 header, key, trim, MAC, context and retained clear, SPI1 release, board restore, IRQ off, sync and mounted entry. Send failure or return to ROM. No menu, BOOT ANYWAY, SD, MIDI, backup, updates, UART request or APP1 RUN. This changes recovery and update compatibility. Stage 1 maps lack menu, USB, SD and renderer. For error status only, before fallback initialize display without SD probe, draw red rect (0,0,240,16) or red ERROR on row 0, wait one second on success. Neither is a product choice.

A direct-entry control skips unpack and links the same stage 1 immediately after stage 0. Raw 1916 + 3280 = 5196 B, 144 more than A, losing the inner integrity check. No independent hardware startup was validated.

B checks board_hold(KEY_SELECT,1000) after BSS clear before board restore, restores board and enters rx_loop on PLAY. REC remains first. Only count frames and bytes, no command dispatch. BLE still needs link-layer TX. No pairing, persistent storage, APP1 buffer, authentication, ACK protocol, radio teardown or handoff. Clock, IRQ/vector ownership, calibration, DMA, watchdog, stack depth and actual reception are unverified. A future loader must bound and authenticate APP1, validate board/format and CRC, prevent overlap and quiesce radio/interrupts before a trusted handoff. CRC alone cannot authorize code.

The stock linker rejects B. For sizing only, keep origin 0x01C029D4, raise the end and assertion to 0x01C30000, collect .ram_text* before .text and .noinit* and .pool* before .bss. At -Oz initialized data ends at 0x01C0A6F8, 5112 B into stage 0's reservation starting at 0x01C09300 (256 B data and 5120 B stacks). BSS ends at 0x01C0D020 versus A's 0x01C038E8. B overlaps unpack scratch at 0x01C0A800. Its 22991 B pack also exceeds SCRATCH_PACK by 6819 B. Overflow totals are measured sums, never valid joined images.

## Reproduction and limits

1. Work offline in independent scratch copies of m-bootloader f71b87f, FM-1 defaults, no test requests. Set TOOLCHAIN and PI32V2_RUST to PI32v2 LLVM 23.1.8-1 and Rust 1.100.1-1, CARGO_NET_OFFLINE=true with cached build-std dependencies, host Cargo/rustc 1.90. On macOS substitute stat -f%z for stat -c%s. Build `make build/fm1/stage1.bin build/upkr-test` per edit, including regenerated stage0.keep, symbols and origin. Use tools/pack_stage1.py, upkr-test and tools/join_stages.py. No package or device needed.
2. The released fm1-uboot.boot SHA-256 starts 9e6dd8b83c0f258e. Strip 16 bytes, split after 2776 B. Its 11373 B pack decodes to 15760 B. Release payload 14149 leaves 1963 B. CI uses LLVM 23.1.6-2, Rust 1.100.0-1, version 3.1-f71b87f and Upkr a9e56d9 -9 -p 2. That encoder was unavailable offline. **All local rows use an independent greedy encoder producing actual Upkr streams**, not a level-9 reproduction. Repacking the exact decoded release yields 11937 B (+564). Local exported 3.1 and newer tools change stage 0 by -56 and greedy stage 1 by -99, explaining +409 overall. The release difference cannot be applied as a correction to other rows.
3. Encoder recipe after stock call_filter, using rust/src/upkr.rs contexts and probability updates. Start with an empty dictionary. At each byte take the most recent equal three-byte prefix, extend greedily through overlaps, otherwise emit one literal. Index every consumed position. Always send an explicit offset (distance + 1), terminal offset code 1. Record frequency and start for each bit as (p,0) for one and (256-p,p) for zero. Reverse events starting x=4096. If x >= 4096 times frequency, append its low byte and shift right eight. Set x to 256 times integer quotient by frequency plus remainder plus start. Append remaining x low bytes first and reverse the output. Use the stock length/CRC header. Every row decoded identically with the original Rust decoder. Full, SD+SFX, A and B -Oz also passed stock damage/truncation tests. For oversized legacy probes raise host ROOM to 65536 for equality only.
4. For B, copy [radio-sizing](../../ble-boot/sizing/radio/) and Sleep3 fm1-base with BSP (tools/build.py SHA-256 8d0c3f9a985b1088de1b783d8f457e20b010f01aa39459c47ce7e0f0f49b68dd). Use run.py mode B options with ble_pairing=false, unity_opt="z" or "s", FM1B_TOOLCHAIN=open and FM1B_OPEN_TC pointing at LLVM bin. Collect unity.o immediately after compilation, ignoring the standalone app link. In bt_own.c force the load-miss branch and replace the store-save condition with false. In fm1_flash.h replace RAMFN's section/noinline/used attributes with noinline alone to let unused flash helpers drop. Replace entry.c by this sizing sink.

```c
static volatile uint32_t frames, bytes_seen;
void rx_loop(void) {
    fm1_time_init();
    ble_start();
    for (;;) {
        ble_poll();
        const uint8_t *p;
        uint32_t n;
        if (br_frame(&p, &n)) {
            frames++;
            bytes_seen += n;
            br_done();
        }
    }
}
```

5. Weaken memcpy, memset and memcmp in unity.o with llvm-objcopy --weaken-symbol so MBL supplies them. Append that object after core.o to the normal stage1 link, no other application objects or unresolved-symbol overrides. Extract .text with llvm-objcopy -O binary. B -Oz SHA-256 2b0553461a7473f10e195c758d4e4f09591dc1e64444e249857280a2edcaf759. The map retains ble_start (1796 B), fm1_ble_rf_exec (2098), ble_wl82_rx_irq (938), event IRQ (1754), LL, ATT, ble_poll (852), br (664 B BSS) and rx_loop (50). No plat_store or flash programmer required.
6. ROM rescue uses reset, and loader.rs receives USB callbacks. Neither provides BLE. The above radio functions are linked into the flash payload for RAM execution. No unresolved imports or immediate address in 0xFFC00000–0xFFCFFFFF found in B disassembly. No authoritative chip ROM symbol inventory available locally. This establishes no usable ROM stack for this build and cannot rule out undocumented services.

Earlier control keeping PLAY menu, USB MIDI RUN and APP1 checks after SD/SFX cuts used -Os and fed br_frame with F0/F7 into mu_rx from mu_idle after starting radio beside USB. This is an unsafe shared parser for sizing only, with no BLE replies or transport isolation. With storage disabled but stock grouped RAMFN, raw stage 1 was 47260 B, packed 34060 B, total 36780 (+23347 over stripped, 20668 over slot), RAM end 0x01C127E8. Keeping storage gave 48648 raw and 37892 total. These are different feature sets from B. Standalone [slim](slim-wireless-loader.md) LZMA sizes never enter the arithmetic.

Host checks also passed MBL contract and formats, fm1-base ble_remote_test, ble-boot/sizing/slim/check.py and recovery-lab analyzer/adapter unit tests. They do not exercise a modified cold boot.
