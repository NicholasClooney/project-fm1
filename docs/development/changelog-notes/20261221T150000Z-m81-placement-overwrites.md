---
subject: "fix(fm1-ram-portal): report only erased data as overwrites in the placement table"
title: "Placement table overwrites field"
---

- Each flasher slot in `placements.json` now says what the install overwrites ("nothing (reviewed free space)") and, separately, which data sits next to it. It replaces the old `affects` field, which read as if that neighbouring data was damaged.
