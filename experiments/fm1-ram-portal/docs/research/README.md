# Research

- [M53 independent boot](independent-boot-results.md) reports separate PI32v2 boot and protocol sizes, radio blockers and host tests.
- [Recovery overview](recovery-overview.md) summarizes host results, version support and open hardware questions.
- [layout-review.md](layout-review.md): 1 MiB flash layout and the 64 KiB recovery region candidate [0xB9000, 0xC9000); why to test in RAM first (Chinese).
- [tp-diff.md](tp-diff.md): Sleep3 `tp/` against `firmware/tidepool` and the base pins; nothing to import.
- [slim-wireless-loader.md](slim-wireless-loader.md): sizing for a BLE MIDI RAM loader (D and E variants).
- [hub-catalog-screen.md](hub-catalog-screen.md): 530-entry Hub screen and the 0xC2000 candidate.
- [boot-budget.md](boot-budget.md) measures FM-1 boot features, minimal XIP and a linked BLE MIDI receiver.
- [ble-budget.md](ble-budget.md) breaks down the linked BLE cost and measures a bidirectional GATT echo with and without status.
- [rom-wireless.md](rom-wireless.md) checks WL82 mask ROM evidence for reusable BLE and Wi-Fi services.
- [boot-compression.md](boot-compression.md) compares linked receiver sizes, host codecs and unpack memory limits.
- [rf-minimization.md](rf-minimization.md) profiles BLE RF startup and tests lossless replay compression against the boot limits.
- [alternate-rf.md](alternate-rf.md) tests WL82 SDK link dependencies and the stored-trim budget with custom GATT.
- [packed-function-profile.md](packed-function-profile.md) ranks packed functions and tables and checks RF and decoder savings by relinking.
- [gatt-receiver-comparison.md](gatt-receiver-comparison.md) compares checked boot, radio, echo and equivalent C and Rust GATT receivers on PI32v2.
- [jieli-rf.md](jieli-rf.md) measures JieLi VCO and trim dependencies and mixed BSP links against M47.
- [ram-layout.md](ram-layout.md) checks PI32v2 decoder reuse, BLE vector conflicts and APP1 staging.
- [wl82-rf-hardware.md](wl82-rf-hardware.md) checks WL82 hopping, ACK, retry and CRC against the offline peripheral model.
- [M73 fused PLAY](fused-play-image.md) compares calibrated Both LTO links, in-place expansion and static memory.
