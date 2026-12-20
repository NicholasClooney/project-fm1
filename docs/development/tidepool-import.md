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
3. Autosave: per-scene loop persistence, debounced autosave, the HOME config screen. Ours only, not for upstream. Works on a real FM1 (user's hardware test).
4. WebAssembly emulator and WebMIDI installer. Ours only, not for upstream.
5. Sleep3 features, from the offline "Tidepool BT Sleep3" snapshot (an untrusted download, hand-diffed against our tree), one commit per feature with a `Tidepool-Feature:` trailer, each building and passing the host tests alone. Ours only, not for upstream:
   - `sleep`: long-press GLO opens a Sleep menu (screen level, key lights, 1-120 min timer, fade-out); enables `backlight = true` in `fm1.toml`.
   - `autosave-delay`: the HOME Config screen picks a 1-60 s autosave delay with SELECT.
   - `knob-turns`: Sleep rows and the loop knobs share one 0-100 `panel_value()` step, so a reversal at the end of a row acts at once; adds the last-turn readout.

6. `lock`: long-press EDIT (1.5 s, nothing else touched) on the normal play screen locks the panel. Music and Bluetooth audio carry on; all key lights and the backlight (at `PLAT_BACKLIGHT_MIN`, as Sleep does) go dark; knobs, keys and short EDIT are ignored. Long-press EDIT again unlocks and the lights and screen come back as they were. Session-only. Not active on the Bluetooth page, HOME config, recording mode, Sleep's menu or a dark screen, where EDIT is unchanged. Short EDIT keeps its uses (canvas delete, Bluetooth saved list) because they act at the press; EDIT held with a key (canvas delete) does not lock. Test: `lock.txt`. Ours only, not for upstream.

Only the Bluetooth commit is meant to go upstream.

The Sleep3 snapshot's `base` and `bsp` are byte-identical to fm1-base `3a13209` and felucca-bsp `033f827`, our existing pins (checked 2026-12-20 with `diff -r`), and fm1-base already has `plat_backlight`, so no pin bump. Its `.fwsc`, `.html`, screenshots, `midi_out.txt` and `web/` build output are not committed; the `.fwsc` is kept in the gitignored `scratch/firmware-builds/` for reference. Nothing was flashed. Host tests need Pillow: run `uv sync --frozen` in `firmware/tidepool/base` (creates an ignored `.venv`) and build with `base/.venv/bin/python base/tools/build.py firmware --host`.

## Update from upstream

`scripts/tidepool-import.sh <repo-or-path> <sha>` imports the first time, or, when `firmware/tidepool` exists, applies the upstream diff from the recorded sha to the new one as a single commit, with a 3-way merge so our edits to files survive. Submodule pins are handled apart: only a pin that changed upstream between the two shas is moved, and only if ours still equals the old upstream pin. Our Bluetooth commit moves `base`, so an upstream pin change there stops the script with a conflict message and you decide by hand. A pin upstream deletes is dropped.

## Export to upstream

`scripts/tidepool-export.sh <branch> <commit>...` runs `git subtree split` on `firmware/tidepool`, then cherry-picks the chosen commits (given as monorepo shas) onto the recorded upstream sha in a new local branch of a scratch clone. Push that branch to a fork yourself later; the script never pushes.

## Toolchains

Host simulator tests need a C compiler and Python only. The browser emulator needs Emscripten. A real-device build needs the JieLi toolchain and SDK, which are downloaded by upstream scripts without checksums. Do not download without checking provenance first. Do not flash the FM1 from this repo's tests.

## Fork and pull request

The user's fork https://github.com/NicholasClooney/fork-tidepool-fm1 is the vehicle for the Bluetooth pull request. `scripts/tidepool-export.sh` prints the push command for it (override with `TIDEPOOL_FORK`) but never runs it, and this repo has no remote for it. Pushing and opening the pull request wait for the user's approval.

## Pins are fetchable

Both pins were fetched from the real URLs on 2026-12-19 with `git clone --recursive`, so they exist today:

- fm1-base `3a1320992d02fc030cc195558d0dfad0368e1085` is the head of `origin/main` of https://github.com/charlesvestal/fm1-base. It carries no tag, so it lives only on `main`; if upstream ever rewrites `main`, the pin could vanish. Keep a local copy of the objects (`git submodule update --init --recursive` caches them in `.git/modules`) or ask for a tag.
- felucca-bsp `033f8279df35af942973964fae01872be12759a1` is the head of `origin/main` of https://github.com/hugelton/felucca-bsp, the pin fm1-base `3a13209` records.

Check again with `git submodule update --init --recursive`.

## Notes for agents

- `firmware/tidepool/web/tp.wasm` is upstream's own committed artifact. It stays so the import tree equals upstream's. Never rebuild and commit it; build the emulator with `scripts/tidepool-build.sh web`, whose output is gitignored.
- `fm1.toml`'s `bt_audio_sim = true` only affects the host simulator and the browser emulator (fm1-base `tools/build.py`, `bta_sim()`): a stand-in radio so the app links and the tests run. The device build never uses it, so the exported Bluetooth commit ships no simulator into the firmware.
- Export needs `TIDEPOOL_EXPORT` under `scratch/`; the script deletes that folder first.

## Verified (2026-12-19)

- Host simulator: all nine scripts in `firmware/tidepool/firmware/tests` pass from a clean recursive clone. Pillow 13.0.0 comes from fm1-base's `uv.lock` (hash locked) in a venv outside the repo.
- Export: the Bluetooth commit alone lands on upstream `3c2e588`, and its tree equals the commit's `firmware/tidepool` tree.
- Update: `3c2e588` to `34e2e40` applies as one commit and keeps our `base` pin. A moved upstream pin stops with a conflict message.
- Browser emulator: built with Emscripten 7.0.5 (`8a4769663e53a3b44b1da03809cb079b45e032a4`) from emsdk `7f4280111b8477703938110161e480c85229f710` (release build `0c579737e35d4ae5609d3984dbda51ac113f7dff`, installed with `emsdk install 7.0.5` from storage.googleapis.com into a scratch folder). **emsdk does no archive SHA verification**: it downloads over HTTPS from storage.googleapis.com and trusts that, then deletes the archives, so no checksum was recorded. Python 3.13.3 for emsdk came the same way. `scripts/tidepool-build.sh bundle` makes the one-file page. Not opened in a browser, and the screen reader voice is not included (no fm1-reader).
- **Skipped on purpose**: the JieLi device firmware build (JieLi toolchain, AC79 SDK, Docker) and so the web installer page, which needs a release `.fwsc`. Nothing was flashed or sent to an FM1.

## Auto-sync to the fork

`.github/workflows/tidepool-sync.yml` runs `scripts/tidepool-sync.sh` on every push to `main` that touches `firmware/tidepool/**`, and on `workflow_dispatch`. It exports every non-import Tidepool commit onto upstream's current `main` and force-pushes the result to the fork's `main` with `--force-with-lease` (the fork's `main` is disposable and gets overwritten). The fork's `bt-audio-output` branch is never touched. Auth is a write deploy key on the fork (title `tidepool-sync`), stored as the repo secret `TIDEPOOL_FORK_DEPLOY_KEY`. Dry run locally: `DRY_RUN=1 TIDEPOOL_FORK_URL=https://github.com/NicholasClooney/fork-tidepool-fm1 scripts/tidepool-sync.sh`.
