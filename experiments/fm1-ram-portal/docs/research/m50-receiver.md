# M50 minimum boot and BLE receiver

Checked local boot fits. Even a single unauthenticated 256-byte transfer over the reused radio exceeds all three limits. Changing just the receiver to Rust costs 160 initialized bytes in the stock RF build. That result applies to this implementation and toolchain.

## Offline whole links

Bytes. Raw includes 2,516 stage 0 bytes (startup and decoder included). Flash includes those same bytes plus the filtered stage 1 Upkr pack including its 8-byte header. The 16-byte BANKCB wrapper is outside. Unpack counts the pack alone, with the 641 probability bytes separate. Private counts initialized stage 1 and aligned BSS from 0x1c029d4 to __ram_end, before stage 0 data and 5,120 reserved stack bytes. The whole low RAM span from 0x1c02000 adds 2,516. No measured high-water mark. Negative room means overflow.

| Stock RF | Raw | Flash / 16112 | Private / 26924 | Unpack / 16172 | Room flash, private, unpack |
|---|---:|---:|---:|---:|---|
| Boot, PLAY to ROM | 5848 | 5031 | 3924 | 2515 | +11081, +23000, +13657 |
| + radio through write sink | 30248 | 20544 | 32012 | 18028 | -4432, -5088, -1856 |
| Echo-only reference | 30372 | 20646 | 32140 | 18130 | -4534, -5216, -1958 |
| C transfer | 30484 | 20741 | 32516 | 18225 | -4629, -5592, -2053 |
| Rust transfer | 30644 | 20834 | 32676 | 18318 | -4722, -5752, -2146 |

In order raw / flash / private / unpack, adding the radio and sink costs 24400 / 15513 / 28088 / 15513. C adds 236 / 197 / 504 / 197 over sink, Rust 396 / 290 / 664 / 290. Against echo C adds 112 / 95 / 376 / 95, Rust 272 / 188 / 536 / 188. Echo uses notification and Write Command. Both receivers replace that path with Write Request and its existing ATT response. Only the C to Rust comparison holds functionality fixed. Both have 262 B state, receive symbols of 200 and 236 B respectively. Helpers, alignment, GC and compression context affect whole differences.

| [M47 RF](rf-minimization.md), same boot | Raw | Flash | Private | Unpack | Room flash, private, unpack |
|---|---:|---:|---:|---:|---|
| Radio sink | 28804 | 19593 | 30572 | 17077 | -3481, -3648, -905 |
| Echo-only | 28928 | 19718 | 30692 | 17202 | -3606, -3768, -1030 |
| C | 29040 | 19788 | 31068 | 17272 | -3676, -4144, -1100 |
| Rust | 29200 | 19915 | 31228 | 17399 | -3803, -4304, -1227 |

M47 echo deltas in the same order are +112 / +70 / +376 / +70 for C and +272 / +197 / +536 / +197 for Rust. Rust costs 127 packed bytes over C here versus 93 above. M47 Rust initialized end 0x1c09210 appears to fit until BSS takes it to 0x1c0a3d0. These are expanded-link estimates with real symbols, never installable images. The new policy changes even echo (+15 flash over M47). Do not sum independent compression savings.

## Boot and transfer contract

[policy.rs](../../ble-boot/m50-receiver/policy.rs) replaces the stage 1 decision path after BSS clear. Reuse MBL stage 0 for power, clocks, REC held 1 s before unpack, and retained usb_update_mode plus reset into ROM USB on REC/config/unpack failure. PLAY held 1 s selects the receiver before flash access. Otherwise identify 1 MiB, negotiate width, mount, map XIP, check every mapped file CRC, populate retained header and context including trim and MAC, release SPI1, restore board, mask IRQ and synchronize before the **local** entry. Failed checks and returning entries go to ROM. No menu, update, SD, USB MIDI, display, bypass or forced boot. The measured PLAY loop polls forever. A wedged start or lost connection still needs physical reset and REC. A production path needs a watchdog and bounded timeout to rescue.

Use one custom service, one outstanding ATT Write Request, MTU 23. Each value is total u16 LE, offset u16 LE, 1–14 data bytes, then CRC-16/CCITT-FALSE big endian over prefix and data. Limit total to 256. Success 0x13 allows the next chunk. Lost response permits only exact last-chunk replay. Error 0x80 leaves state unchanged. No queue, allocation, Write Command delivery or execution. The IRQ callback assumes serialized, non-reentrant access. ACK means staged only. Clients must stop on permanent errors and bound retries. One session lasts until reset, including disconnects. There is no peer binding, whole-image check, reconnect negotiation or protection against another writer. The C and no_std Rust implementations share the same C ABI.

## What an ordinary phone or desktop needs

- Keep WL82 RF calibration, oscillator/PLL, timebase, DMA and both RX and event IRQ services. Replay compression preserves more evidence than omitting live trim. Hardware startup, vector installation, latency, watchdog servicing and radio ownership remain unverified. M45 empty bodies are dependency probes only.
- Keep connectable advertising, identity, scan response as used, connection timing, channel maps, hopping, supervision, LL sequence/ACK/retransmission, termination, control replies and TX even for receive-only data. A replacement must handle common feature, length, PHY and parameter requests or respond correctly when unsupported. Central mode, scanning as central, multiple links, high PHY rates and extended advertising are unnecessary here.
- Keep fixed ATT L2CAP framing, length checks and bounded fragment handling, LE signaling responses and explicit refusal of unsupported security. Dynamic credit channels, EATT and bulk buffering can go. Pairing/bond persistence is optional for this open test service. Some client policies require encryption. No claim of universal compatibility.
- Keep GAP/GATT discovery, UUID search, declaration and descriptor reads, MTU exchange capped at 23, invalid-handle and unsupported-request errors and write responses. A static table could replace the general dispatcher. Remove MIDI/SysEx, notifications, CCCDs and long writes in a future fixed database with a cache strategy. This probe still carries legacy descriptors and empty reads despite advertising write-only, and ignores Commands. Retest cache invalidation, client discovery, busy TX and disconnect behavior before treating it as a product service.

## Missing trusted APP1 costs

No executable staging or trust decision. For N resident bytes, replacing the test array requires at least N minus 256 extra storage for N >= 256, plus alignment, checked address ranges, manifest, authentication workspace and stack. Wider lengths may change the wire format. Prove disjointness from boot, unpack, vectors, DMA, retained state and stacks across lifetimes. Bind board, version, length and contents to an authenticated manifest with a provisioned trust anchor and replay policy. Validate APP1 structure, segment bounds, CRCs and entry independently. CRC cannot authorize code. Require timeout/failure cleanup, radio stop, interrupt and DMA drain, clock and vector restoration, synchronization and audited handoff. All such flash, RAM and time costs are unmeasured. No credit for hypothetical ROM, overlays or reused scratch.

## Reproduce offline

Use an isolated experiment scratch directory, [M44 B](boot-budget.md) as preserved by M46 including rust/src, built sysroot, core, stage 0 and host tool rlib in scratch/B. Inputs remained available. Stage 0 SHA-256 starts 66098e3fb4183e46. Use M46 official Upkr (98cd9bf347fd9cb3), LLVM 23.1.8-1, Rust 1.100.1-1, host Rust 1.90 and Python 3.13 with Sleep3 builder dependencies. Use [M45](ble-budget.md) environment and absolute paths.

```sh
export RUSTC_BOOTSTRAP=1 FM1B_TOOLCHAIN=open FM1B_OPEN_TC="$TOOLCHAIN/bin" JIELI_TOOLCHAIN=open
export UPKR="$M46/official/bin/upkr"
bash ble-boot/m50-receiver/test.sh
python3 ble-boot/m50-receiver/measure_links.py "$FM1_BASE"
python3 ble-boot/m50-receiver/measure_links.py "$FM1_BASE" --m47
```

Each invocation replaces scratch/m45 outputs. Rows print name, stage 0, raw, flash, pack, end, RAM span including stage 0, flash room, pack room and private room. Both receiver objects use PI32v2 size optimization (Clang -Oz, Rust opt-level=z), separate native objects without cross-language inlining, same unity object, MBL LTO and linker. M45 applies call filtering and official -9 -p 2 via UPKR, then compares decoded bytes. All ten links passed decode. Four host tests passed including shared maximum-length session, every single-bit corruption per chunk, duplicate and invalid bounds. Fake central passed advertising, LL, discovery, write, retry and CRC rejection for both implementations. Recovery analyzer and adapter passed 11 tests. No hardware, real client, cold boot, execution of received bytes or flashing.
