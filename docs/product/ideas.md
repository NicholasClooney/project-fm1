# Firmware ideas

Summary: ideas for the custom firmware in `firmware/` (no experiment owns them), each with a status and outcome.

| Idea | Status | Outcome |
|---|---|---|
| Contribute Tidepool's Bluetooth audio upstream (FX button, A2DP) | PR open | Exported alone onto upstream `3c2e588` and opened as https://github.com/pjh-133/tidepool-fm1/pull/2 from branch `bt-audio-output` of https://github.com/NicholasClooney/fork-tidepool-fm1. |
| Autosave and per-scene loop memory in Tidepool | Built, works | Host simulator tests pass and the user confirmed it on a real FM1. Not offered upstream yet. |
| Browser emulator and WebMIDI installer for our Tidepool build | Built | `scripts/tidepool-build.sh web`, `bundle` and `installer`. Emulator and one-file bundle build with Emscripten 7.0.5; the installer page needs a device build, which was skipped. Ours only. |
| Panel lock on a long press of EDIT in Tidepool (music keeps playing, lights and screen off, input ignored) | Built, host-tested | Branch `m33-lock`, `Tidepool-Feature: lock`. 1.5 s hold on the normal play screen of the preset banks only; the Blank Canvas keeps EDIT for deleting loops. Not tried on a real FM1. Ours only. |
| Standalone Wi-Fi flasher v1 (our own app, not part of Tidepool) | Design started | [Wi-Fi flasher v1](../../experiments/fm1-ram-portal/docs/development/wifi-flasher-v1.md). Build and verify the RAM app and boot budget first. No installation approved. |
