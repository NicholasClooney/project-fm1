# Full Wi-Fi v1 firmware support

Decided 2026-12-20. Scope: fm1-ram-portal Full Wi-Fi Loader v1. Status: active.

**Decision.** Mark a firmware version **supported** only after validating the Full Wi-Fi recovery flow for that exact version and explicitly listing it as supported. Mark every other version **unsupported**, including unknown versions, other releases of the same firmware and provisional candidates.

**Supported versions.** None yet. The [first adapted version](2026-12-20-recovery-order.md) is a validation target. Keep provisional candidates outside the supported list.

**Why.** Build sizes and flash layout checks can identify a possible fit. They cannot establish that recovery starts, survives an update or works after an interruption. [Phase 03](../development/phase03-install.md) exercises synthetic flash on the host. Neither sizing nor simulation validates a firmware version.

**How to apply.** Add each supported firmware name and exact version here with a link to its validation evidence. Use the same status in compatibility tables and user-facing instructions. This decision authorizes no device writes.
