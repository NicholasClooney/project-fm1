---
subject: "feat(fm1-ram-portal): accept the real Sleep 3 container in the flasher"
title: "Wi-Fi flasher accepts the real Tidepool Sleep 3 package"
---

- The flasher's package engine now takes any `FM-1_<id>` identity, a trailing `ota.bin` member (checked, never written) and the real file length. Only `flash.bin` sectors inside the allowed range are written.
