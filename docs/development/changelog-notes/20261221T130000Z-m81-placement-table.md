---
subject: "feat(fm1-ram-portal): add the per-version Wi-Fi flasher placement table"
title: "Wi-Fi flasher placement table"
---

- New `recovery/hub/report/placements.json` lists, per firmware package, the flash slot for the packed and unpacked Wi-Fi flasher, or why it is unsupported.
- Only AMB-1, FMini-1, Mutable Dreams (packed only) and Tidepool Sleep 3 have slots so far. Every other version needs a source review.
