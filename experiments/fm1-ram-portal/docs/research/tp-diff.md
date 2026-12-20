# Sleep3 `tp/` vs `firmware/tidepool`

Summary: the bundle's `tp/` (custom Tidepool Sleep 3 with base and BSP) was diffed on 2026-12-20 against `firmware/tidepool` and the pins fm1-base `3a13209` / felucca-bsp `033f827`. `tp/` is not committed and `firmware/` is unchanged.

- `tp/base` (including `bsp`) is byte-identical to fm1-base `3a13209` with felucca-bsp `033f827` (fresh clone, `diff -r`). No pin change.
- Only two files differ elsewhere, and both are ours being newer: `firmware/app.c` lacks the panel lock (long-press EDIT) that `firmware/tidepool` has; `firmware/fm1.toml` differs by a comment on `bt_audio_sim`.
- `firmware/tidepool/firmware/tests/lock.txt` exists only here. `tp/` has `midi_out.txt` and `firmware/web/` build output, which are not committed.
- Everything else (`src/`, `host/`, `plugin/`, `tools/`, `web/`, `docs/`, README, build scripts) is identical.
- Result: nothing to import from `tp/`. Use the four historical `Tidepool-*` ZIPs in `scratch/archives/` only for reference; the early Sleep builds have the reversed-knob bug.
