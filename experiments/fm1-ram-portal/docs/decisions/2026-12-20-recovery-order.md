# Browser Recovery and experiment order

Decided 2026-12-20. Scope: fm1-ram-portal. Status: active.

**Decision.** Do [Phase 03](../development/phase03-install.md) on the host first. Phase 05 can research placement and compatibility in parallel. Prefer standalone full Wi-Fi Recovery if it can coexist with most third-party firmware. A phone browser should suffice without changes by firmware authors. Keep slim BLE as a fallback requiring a separate sender.

**Evidence.** The user reports byte-for-byte equality of the same unit's 1 MiB USB and Backup 02 Wi-Fi images. Reboot and save checks remain unconfirmed. This supersedes the pending comparison in the [historical handoff](../development/handoff-2026-12-20.md). It establishes neither restore nor installation safety.

**How to apply.** Preserve Backup 02. Model interrupted updates and measure the Wi-Fi build before choosing a storage budget. M36 screens gaps separately. A fit alone cannot prove boot discovery, survival through updates or compatibility. Keep unknowns visible. No resident install, bootloader change or hardware operation follows from this decision.
