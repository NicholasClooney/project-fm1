---
subject: "feat(tidepool): run the Tidepool emulator in a browser and bundle it as one page"
title: "Tidepool: browser emulator with Bluetooth demo devices, one-file bundle"
---

- The browser emulator lists two demo Bluetooth devices, so the FX page can be tried without an FM1. `scripts/tidepool-build.sh web` builds it and `bundle` packs it into one offline HTML file.
- Built with Emscripten 7.0.5 and bundled into one offline HTML page; the page was not opened in a browser and has no screen reader voice.
- `scripts/tidepool-build.sh installer` would make the WebMIDI installer page from a release package, but the device firmware build was skipped, so the installer is untested. Nothing was flashed.
- Needs Emscripten on your PATH, which this repo does not install for you.
