---
subject: "feat(m23-1): make the blind listening page phone-friendly with a dark theme"
title: "Blind listening page for phones, dark by default"
---

- The blind listening page (`tools/m23_1/blind/`) is now a single column with 48 px or larger tap targets for play, loop and rating, no horizontal scroll, and a 17 px base font.
- Dark theme by default. Playback starts on tap in iOS Safari: the AudioContext is resumed and a silent inline audio element is started inside the tap, so it also plays with the ring switch on silent.
- Slot mapping, clips and results path are unchanged, so an ongoing test is not reshuffled. Not yet tried on a real iPhone; checked in headless Chromium at 390x844.
