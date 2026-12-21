---
subject: "feat(fm1-ram-portal): let the MB WIFI item scan candidate flasher slots"
title: "MB finds the Wi-Fi flasher in any per-firmware slot"
---

- The bootloader's WIFI item tries four candidate slots and runs the first whose file matches its pin, so a flasher that moved with a firmware flash is still found. Cost 62 B, 1,062 B left of the budget.
- Host-tested and size-measured only. The pin and the slots are not flashed anywhere.
