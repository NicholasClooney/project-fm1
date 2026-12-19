---
subject: "feat(tidepool): autosave each scene's loops and add a HOME config screen"
title: "Tidepool: per-scene loop memory, autosave and a config screen"
---

- Each scene remembers the loops you picked by hand (settings format TDP9, TDP8 still read). After a power cycle they come back armed and wait for PLAY.
- Edits save by themselves two seconds after the last change, not while switching scenes or recording. A short press of HOME opens a config screen where OCT +/- turns autosave on or off; a long press of HOME still plays the surprise mix.
- **Known not working**: autosave does not seem to save in real use yet and has not been investigated. Use SAVE for now. Only the host simulator tests pass; nothing was run on an FM1.
