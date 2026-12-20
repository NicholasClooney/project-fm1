---
subject: "feat(stone-age-fm-mk2): add the t0 window A/B/C/D comparison and MIDI check scripts"
title: "t0 window comparison: Mix7 with only Air or only Dry replaced, and a per-note MIDI check"
---

- `tools/m40_compare.py` builds a 20 s file (original, Mix7, Mix7 with FM Air, Mix7 with FM Dry) plus per-layer solo, in-mix and muted files; `tools/m40_midi_check.py` flags octave pairs, harmonics and weak notes per beat without deleting any; `tools/m40_gm_diff.py` compares Mix7 and the old GM with numbers; `tools/m40_page.py` writes a plain page. See `docs/technical/window-compare.md`.
- All checks are numeric, nobody has listened yet; audio stays in gitignored `scratch/`.
