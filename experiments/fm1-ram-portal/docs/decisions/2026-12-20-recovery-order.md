# Browser Recovery and experiment order

Decided 2026-12-20. Scope: fm1-ram-portal. Status: active.

**Decision.** Choose the Full Wi-Fi Loader for v1/PoC. First validate the experience on one adapted firmware version. The user scans a QR code and completes the flow in a phone browser without a separate sender. Keep minimal BLE as a fallback that requires a sender.

Supporting most third-party firmware without changes by their authors is a later improvement. Phase 05 can research placement and compatibility in parallel.

**Evidence.** The user reports byte-for-byte equality of the same unit's 1 MiB USB and Backup 02 Wi-Fi images. Reboot and save checks remain unconfirmed. This supersedes the pending comparison in the [historical handoff](../development/handoff-2026-12-20.md). It establishes neither restore nor installation safety.

**How to apply.** Preserve Backup 02. Limit [Phase 03](../development/phase03-install.md) to host simulation with synthetic packages and flash, including interrupted updates, and Wi-Fi build size measurements. No device writes. M36 screens gaps separately. A fit alone cannot prove boot discovery, survival through updates or compatibility. Keep unknowns visible. No resident install, bootloader change or hardware operation follows from this decision.
