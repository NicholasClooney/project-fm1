---
subject: "feat(fm1-ram-portal): require the flasher notice for files chosen by hand too"
title: "Hub picker asks for confirmation before any manual flash"
---

- A .fwsc chosen with the file picker now also shows the four notices (room, overwrite, risk, reinstall) and stays locked until the user ticks "I have read this". Offline, a built-in copy of the notices is used.
- The Hub path shows the variant's `overwrites` as the impact (older files' `affects` still read). Host-tested only, not run on a device.
