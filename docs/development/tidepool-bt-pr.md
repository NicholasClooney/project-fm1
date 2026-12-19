# Tidepool Bluetooth audio: draft upstream pull request

Summary: the draft title and description for sending our Bluetooth audio commit to https://github.com/pjh-133/tidepool-fm1 from the fork https://github.com/NicholasClooney/fork-tidepool-fm1. The pull request is open: https://github.com/pjh-133/tidepool-fm1/pull/2, from branch `bt-audio-output` (commit `05dd003`) of the fork.

## Where it stands

- Export branch: `m27-bt-upstream`, in the gitignored clone `scratch/tidepool-export` of the `m27-tidepool` worktree. One commit on upstream `main` at `3c2e5884e62fbd02b69433ccd03d47885f020646`, fetched fresh on 2026-12-19. Upstream had no newer commits, so there were no conflicts.
- Made with `TIDEPOOL_BASE=main scripts/tidepool-export.sh m27-bt-upstream <monorepo sha of the Bluetooth commit>`. To publish, with approval: `cd scratch/tidepool-export && git push https://github.com/NicholasClooney/fork-tidepool-fm1 m27-bt-upstream`.
- Pin: upstream still pins fm1-base `4587fda`. The PR moves it to fm1-base `3a1320992d02fc030cc195558d0dfad0368e1085`, which is still the head of fm1-base `main` and fetchable (felucca-bsp `033f827` through fm1-base's own submodule). It is the revision the author's hardware build used, so it is kept rather than a different head. fm1-base has no tag there, so the maintainer may prefer another revision.
- `bt_audio_sim = true` stays in the PR. It is read only by `bta_sim()` in fm1-base `tools/build.py:1139`, which feeds the host simulator and browser emulator compile lines (`build.py:2233`, `build.py:2367`). The device build turns Bluetooth audio on from `bt_audio` alone (`build.py:1439`), so the setting never reaches the firmware. It is needed: with it removed, the host simulator fails to link (undefined `plat_bta_*` symbols; the stand-in in `base/host/plat_host.c:834` is compiled only with `FM1B_BT_AUDIO`), so upstream's host tests and emulator could not build.

## Title

Add Bluetooth audio output (A2DP) on the FX button

## Description

Tidepool now builds with fm1-base's own Bluetooth stack and can send its audio to Bluetooth speakers and headphones.

**What it adds**

- On the normal play screen, FX opens a Bluetooth audio page. The first time, it scans. OCT +/- picks a device, SAVE connects, and FX leaves the page once it shows STREAMING. SEL scans again, EDIT lists saved devices, ENV turns Bluetooth audio off. While connected, SAVE disconnects.
- `fm1.toml`: `ble = true`, `ble_stack = "own"`, `bt_audio = true`, `ram_layout = "packed"`, plus `bt_audio_sim = true` for the host simulator and browser emulator.
- fm1-base moves from `4587fda` to `3a13209`, which has the Bluetooth audio stack.
- The store gets one more record (`OBJ_BLE`, flash `0xDE000`) for saved devices. The Blank Canvas slots and settings keep their addresses.
- Tests: a new `tests/bluetooth.txt`, and `tests/basic.txt` leaves the Bluetooth page before the preset test.

The change is `firmware/app.c` (three lines), `app.h`, `fm1.toml`, the new `tide_bt.h`, and the tests. Nothing else in the firmware changes.

**How it was tested**

- Host simulator: all seven test scripts pass on this branch (`autoplay`, `basic`, `bluetooth`, `canvas`, `instruments`, `migrate`, `newbanks`), built from a fresh recursive clone with fm1-base `3a13209`. The Bluetooth script drives fm1-base's stand-in radio (`bta add`, connect, disconnect, drop), not a real one.
- The browser emulator builds with Emscripten 7.0.5.
- Hardware: the author ran an offline build of this change on their FM-1 (build FM-1_8600). That is the only hardware test, and I cannot reproduce it from this branch. It is not a test of sound quality, pairing that survives a power cycle, power use or long play.

**Known limits**

- No device firmware build was made for this PR branch. It was not flashed here.
- Audio has latency, as fm1-base documents for Bluetooth audio.
- No automatic reconnect at power on.
- In the browser emulator, the FX page has no devices to pick unless a script adds them, because the demo devices are not part of this change.
- It moves fm1-base to the head of its `main`, not a tagged release.
- Bluetooth audio needs RAM: fm1-base's packed RAM layout is switched on, and the headroom on a real FM-1 with all loops playing has not been measured.
