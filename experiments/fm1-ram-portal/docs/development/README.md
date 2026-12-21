# Development docs

- [M58 observation protocol](../../ble-boot/m53-boot/irq-study/observations.md) checks IRQ and DMA traces offline.
- [M53 independent boot](independent-boot-plan.md) plans the first PI32v2 measurement and parallel radio and protocol checks.
- [phase03-install.md](phase03-install.md) plans the M37 synthetic browser install, recovery tests and Wi-Fi sizing.
- [Phase 3.5 Wi-Fi upload](phase35-upload.md) plans a RAM-only phone upload. [Compare seven sizes](../../wifi/phase35/README.md#compare-upload-sizes), browser progress, device counts and receipts up to 1 MiB.
- [M70 device test script](m70-device-test.md): RAM-only hardware run of five upload sizes with a results table.
- [handoff-2026-12-20.md](handoff-2026-12-20.md): M35 bundle hand-off (Chinese) and import notes.
- [Loader gap scan](loader-gap-scan.md) plans the M36 read-only per-target comparison.
- [M77 layout reorganisation](layout-reorg.md) plans the two-batch move of mission folders into topic folders.
- [Wi-Fi flasher v1](wifi-flasher-v1.md): design of our standalone flasher (MB menu entry, resident slot, Tidepool Sleep 3 as first target).
- [Wi-Fi flasher device test](wifi-flasher-device-test.md): three user-confirmed steps (RAM dry run, backup and slot write, one real firmware), stop conditions and rescue.
- [Flasher placements](flasher-placements.md): M81 per-firmware-version slot table for the packed and unpacked Wi-Fi flasher (`placements.json`).
- [fm1-base reserved range](fm1-base-reserved-range.md): draft change and maintainer note so the base flash API refuses a reserved flasher range.
- [Hub picker](hub-picker.md): flasher page variant that lists Firmware Hub firmware with a compatibility verdict, downloads and checks it in the browser, then uploads (M82).
