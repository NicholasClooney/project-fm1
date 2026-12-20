# Per-target Loader placement

Decided 2026-12-20. Scope: fm1-ram-portal layout research. Status: active.

**Decision.** A future installer may choose a different physical address for each target version and Loader size. Screen each target independently. The two existing 64 KiB proposals are examples only.

**Why.** A sample bank on one target can occupy another target's largest gap. A shared address would discard valid research candidates. A resident copy can still be lost on a firmware switch or remain unreachable at boot.

**How to apply.** Keep the target map separate from the old → new erase and data migration analysis. An independent boot path must locate and validate the current copy after relocation, including interrupted moves. No such path is established. [M36](../development/loader-gap-scan.md) stays offline and authorizes no writes.
