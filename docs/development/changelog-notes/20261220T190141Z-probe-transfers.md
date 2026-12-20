---
subject: "feat(fm1-ram-portal): send and verify probe data up to 1 MiB"
title: "Test a Wi-Fi transfer with generated data or a selected file"
---

- Choose 4 KiB, 200 KiB, 1 MiB or a local file from 1 byte to 1 MiB. Sending requires a separate tap.
- Follow upload progress, speed and elapsed time, cancel or retry from zero, and check the byte count and CRC32 against the reply.
- HTTP exposes the data and session key to observers on the LAN. Use non-sensitive data on an isolated network. Hardware testing remains pending.
