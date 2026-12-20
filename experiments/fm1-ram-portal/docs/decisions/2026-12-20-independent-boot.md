# Measure an independent FM-1 bootloader first

Decided 2026-12-20. Scope: fm1-ram-portal M53 research. Status: active.

**Decision.** Write a freestanding PI32v2 image from the ROM entry through checked local XIP and ROM USB rescue. Measure raw first. PLAY selects an explicit unavailable path to rescue until a separate receiver passes its gates. Evaluate a new unpacker only against the same behavior. Keep RF constraints and host protocol tests independent of the first link.

**Why.** M50's 5,031 B includes MBL stage 0. Its radio and short transfer already overflow. M51's best SDK substitution saved two bytes. M52 needed updater space and still found a retained-vector conflict. None measures a new bootloader.

**How to apply.** Follow the [M53 plan](../development/independent-boot-plan.md). Use published hardware and file contracts, new target sources and an audited input list. Label host models, borrowed tools and unresolved hardware behavior. Keep ROM recovery ahead of optional code. Reject overflow, unknown memory ownership or incomplete trust checks. This research leaves the [Wi-Fi v1 choice](2026-12-20-recovery-order.md) and support policy unchanged. No hardware, installer or flash operations.
