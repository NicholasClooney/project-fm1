# Decisions

- [Independent FM-1 boot](2026-12-20-independent-boot.md) defines the M53 source boundary and proof required for BLE.
- [2026-12-20-recovery-order.md](2026-12-20-recovery-order.md) sets the Phase 03 simulation boundary and the preferred wireless path.
- [Full Wi-Fi v1 firmware support](2026-12-20-wifi-v1-support.md) defines the validation rule and lists supported versions.
- [Per-target Loader placement](2026-12-20-loader-placement.md) keeps residence, transition and boot discovery separate.
- [Layout by topic](2026-12-20-layout-by-topic.md) groups mission folders into `ble-boot/`, `wifi/`, `recovery/` and `tidepool-bt/`.
- [Wi-Fi flasher is our own standalone app](2026-12-21-wifi-flasher-standalone.md): not part of Tidepool; Tidepool Sleep 3 is the first target; device test in three user-confirmed steps.
- [Flasher keeps itself across a firmware flash](2026-12-21-flasher-self-preserve.md): placement lookup, `X-FM1-Keep: lose`, seal and fixup, config tail, MB candidate slots (+62 B).
