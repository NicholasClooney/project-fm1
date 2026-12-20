---
subject: "fix(fm1-ram-portal): confirm the upload from receipt response headers"
title: "Confirm an upload even if the phone never finishes the reply body"
---

- The device now repeats the receipt in `X-FM1-Bytes` and `X-FM1-CRC32` response headers. The page confirms from them as soon as the headers arrive, and shows a mismatch if the body later disagrees.
- The final screen no longer says "WiFi lost" after a normal REC (it says "Radio off"), and its counters now count one transfer instead of the whole session.
- Verified offline with host and browser tests. A phone that stalls on the body is unconfirmed on hardware.
