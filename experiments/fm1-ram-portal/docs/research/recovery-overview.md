# FM-1 recovery research

[Full Wi-Fi recovery](../decisions/2026-12-20-recovery-order.md) is the first choice for one adapted firmware version. **No version is supported yet.** The [support list](../decisions/2026-12-20-wifi-v1-support.md) requires validation of each exact version.

## What the host established

- **Phone installation (M37, M41).** The [browser rehearsal](../../rust-poc/phase3/README.md) checks a synthetic package twice and models interrupted writes and retry in memory. The [PI32v2 probe](../../rust-poc/phase3/SIZING.md) compressed to 13 sectors (52 KiB rounded). A runnable recovery image still needs its own budget.
- **Space (M36, M38, M42).** The [per-target scan](../development/loader-gap-scan.md) allows a different address per version. In the [530-entry snapshot](../../recovery/hub/report/placement.md), six entries had contiguous candidates for both 88 and 52 KiB in reviewed source windows, 14 fit neither there and 510 remain unknown. Partition capacity alone overstates coverage.
- **Wireless boot (M44–M48).** The [boot budget](boot-budget.md) allows 16,112 packed bytes. [BLE MIDI and GATT](ble-budget.md) exceeded it. [ROM research](rom-wireless.md) found no verified savings and [compression](boot-compression.md) left the MIDI build oversized. [Lossless RF replay](rf-minimization.md) brought GATT to 19,703 bytes, still over flash and RAM. Even the [placeholder trim experiment](alternate-rf.md) missed both limits.

## What remains unverified on hardware

The [Tidepool PLAY entry](../../../../docs/development/tidepool-wifi-loader.md) (M43) is a design. Independent cold boot, radio operation, USB rescue, save retention and recovery after power loss still need validation. A [candidate address](../decisions/2026-12-20-loader-placement.md) also needs evidence that runtime writes, resets and firmware changes preserve the loader and that boot can find it again.
