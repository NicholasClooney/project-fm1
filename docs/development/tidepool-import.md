# Tidepool firmware import

Summary: the Tidepool firmware for the M-VAVE FM1 lives in `firmware/tidepool` as a squashed subtree. Upstream is imported as one ordinary commit, our changes sit on top as separate commits, and scripts in `scripts/` update from upstream and export commits back out. Nothing here pushes anywhere.

## Layout

- `firmware/tidepool/`: the exact upstream tree of https://github.com/pjh-133/tidepool-fm1, plus our commits. Never add monorepo tooling inside it, so the whole folder can be split out.
- `firmware/tidepool/base`: a gitlink to https://github.com/charlesvestal/fm1-base, registered in the root `.gitmodules`. fm1-base carries its own `.gitmodules` for https://github.com/hugelton/felucca-bsp, so `git clone --recursive` fetches both. Vendored copies of either are never committed.
- `scripts/tidepool-*.sh`: import, update and export.

## Why a squashed subtree

Upstream history stays upstream. Native `git subtree add/pull` makes merge commits and we keep `main` linear, so an import is a plain commit whose message ends with `Tidepool-Upstream: <sha>`. That trailer is how the scripts find the base for the next update or export.

## Commit order

1. Import of upstream `3c2e588` (the exact revision the offline Tidepool BT zip was based on, found by diffing the zip's tree against every upstream commit).
2. Bluetooth: bump fm1-base to the Bluetooth-audio revision and send A2DP audio from the FX button. Self-contained: it must export alone onto upstream, so it never touches autosave or WebAssembly code.
3. Autosave: per-scene loop persistence, debounced autosave, the HOME config screen. Ours only, not for upstream. **Known not working**: on real use autosave does not seem to save yet. Not investigated.
4. WebAssembly emulator and WebMIDI installer. Ours only, not for upstream.

Only the Bluetooth commit is meant to go upstream.

## Update from upstream

`scripts/tidepool-import.sh <repo-or-path> <sha>` imports the first time, or, when `firmware/tidepool` exists, applies the upstream diff from the recorded sha to the new one as a single commit, with a 3-way merge so our commits survive.

## Export to upstream

`scripts/tidepool-export.sh <branch> <commit>...` runs `git subtree split` on `firmware/tidepool`, then cherry-picks the chosen commits (given as monorepo shas) onto the recorded upstream sha in a new local branch of a scratch clone. Push that branch to a fork yourself later; the script never pushes.

## Toolchains

Host simulator tests need a C compiler and Python only. The browser emulator needs Emscripten. A real-device build needs the JieLi toolchain and SDK, which are downloaded by upstream scripts without checksums. Do not download without checking provenance first. Do not flash the FM1 from this repo's tests.
