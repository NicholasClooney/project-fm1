# Ideas

| Idea | Status | Outcome |
|---|---|---|
| Boot the existing m-apps recovery.app from internal Flash without SD, USB or a working Tidepool | proposed | [Full Wi-Fi Loader v1](../../../../docs/development/tidepool-wifi-loader.md) models a 128 KiB Sleep3 slot and a PLAY menu entry. Erase protection and modified boot size remain open. |
| RAM-only recovery/Wi-Fi portal for the FM-1, with the device URL shown as a QR code for a phone on the same LAN | tried | M34 import: host tests and QR matrix checks pass; not verified on a physical screen, camera or device |
| Keep a 64 KiB recovery region in the 1 MiB flash at [0xB9000, 0xC9000) | open | [layout-review.md](../research/layout-review.md): test in RAM first, no writes until partition tables are checked |
| Device hotspot, scanning, BLE receive, persisting the network, flashing | open | not implemented in the current lab |
| Wireless backup of the full flash via the Rust portal (Backup 02, `rust-poc/phase2`) | compared on hardware | User reports identical 1 MiB USB and Wi-Fi images. Reboot and save checks remain unconfirmed. No restore tested here. |
| Upload a phone-selected `.fwsc`, verify it, install by sector and rehearse interrupted recovery | planned first | [Phase 03](../development/phase03-install.md) uses synthetic Flash on the host and sizes the full Wi-Fi path. |
| Full Wi-Fi Loader for one adapted firmware version | selected for v1/PoC | [Decision](../decisions/2026-12-20-recovery-order.md) prioritizes scanning a QR code and using a phone browser. Phase 03 only simulates the flow on the host and measures build size. No device writes. |
| Support most third-party firmware without author changes | later improvement | Phase 05 can research compatibility in parallel. Candidate gaps do not establish that a resident loader can boot or survive updates. |
| Minimal BLE MIDI SysEx loader into RAM, or a receive entry in our own Tidepool | fallback only | Needs a separate sender. [Slim sizing](../research/slim-wireless-loader.md) gives D 25867 B and E 23326 B LZMA, both over the 16 KiB boot region. |
| 64 KiB recovery region at `[0xC2000, 0xD2000)` instead of `[0xB9000, 0xC9000)` | open | [hub screen](../research/hub-catalog-screen.md): no overlap in four checked projects; not safety-certified |
| Wireless flashing, permanent install, dynamic migration, hotspot provisioning | open | not available; no mechanism to verify download provenance (CRC only detects transfer errors) |
| Limit Full Wi-Fi v1 support to explicitly listed, validated firmware versions | decided | [Support policy](../decisions/2026-12-20-wifi-v1-support.md) marks all other versions unsupported, including provisional candidates. Sizing alone cannot establish support. |
| Choose an independent Loader address at install time for each target firmware version. Compare slim BLE (~32 KiB) and full BLE + Wi-Fi (64 KiB or more) across every continuous gap | tried offline | [Per-version scan](../development/loader-gap-scan.md) compares 32, 64 and 80 KiB across Top 10 source windows and accounts for all 530 IDs. Migration and boot discovery remain unverified. |
| Prioritize a whitelist of exact firmware versions and package hashes. Invite third-party developers to declare a reserved range preserved during normal writes, reset and upgrades. | proposed | [Existing snapshot summary](../../hub/report/placement.md). Unknown versions remain unsupported. No entry approved. |
| Community contributions to firmware support | proposed | Users can nominate firmware in an issue or submit a PR with the exact version, package hash, reserved range and test evidence. Maintainers must verify the submission before adding that version to the whitelist. |
