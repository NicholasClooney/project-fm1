---
subject: "fix(fm1-ram-portal): release the radio before waiting and keep the portal IP visible"
title: "Keep the FM1 address visible during uploads"
---

- The upload footer keeps the IP beside the byte count. After Wi-Fi loss the probe clears session state and turns the radio off before waiting for REC with the last result visible.
- Verified offline only. Hardware behavior remains unconfirmed.
