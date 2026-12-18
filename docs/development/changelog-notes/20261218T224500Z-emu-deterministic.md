---
subject: "fix(emu): zero note state so renders are repeatable"
title: "Repeatable emulator renders"
---

- The emulator no longer reads uninitialised feedback memory, so rendering the same notes twice gives identical audio.
