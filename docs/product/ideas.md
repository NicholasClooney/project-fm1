# Firmware ideas

Summary: ideas for the custom firmware in `firmware/` (no experiment owns them), each with a status and outcome.

| Idea | Status | Outcome |
|---|---|---|
| Contribute Tidepool's Bluetooth audio upstream (FX button, A2DP) | In progress | Kept as its own commit; `scripts/tidepool-export.sh` puts it alone on upstream `3c2e588`, verified locally. Fork for the pull request: https://github.com/NicholasClooney/fork-tidepool-fm1. Nothing pushed; waits for the user's approval and a hardware check. |
| Autosave and per-scene loop memory in Tidepool | Built, not working | Passes the host simulator tests but does not seem to save in real use. Not investigated. Stays out of upstream until it works. |
| Browser emulator and WebMIDI installer for our Tidepool build | Built | `scripts/tidepool-build.sh web`, `bundle` and `installer`. Emulator and one-file bundle build with Emscripten 7.0.5; the installer page needs a device build, which was skipped. Ours only. |
