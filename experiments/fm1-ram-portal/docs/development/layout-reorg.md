# M77 layout reorganisation plan

This plan moves `experiments/fm1-ram-portal` from ~15 mission folders and ~20 loose root files into four topic folders, in two batches. It is a pure move: no behaviour changes, no deletions. Decision: [layout by topic](../decisions/2026-12-20-layout-by-topic.md).

Batch 1 runs now. Batch 2 waits until M70-1 (uses `rust-poc/phase35`, `rust-poc/backup`) and M76 (BLE storage research docs) have landed. Batch 2 runs on a fresh branch from the `main` that contains them.

## Target layout

```
fm1-ram-portal/
  README.md AGENTS.md .gitignore LICENSE LICENSES/ NOTICE.TXT
  ble-boot/          BLE RAM boot image chain (offline sizing)
    m50-receiver/ m50-profile/ m53-boot/ m59-rf/ m61-joint/ m66-joint/
    m67-expand/ m68-peripheral/ m71-play/ m72-asm/ m73-fused/ m74-rf-stream/
    ble-study/       (batch 2, from rust-poc/ble-study)
    sizing/          radio/ slim/ bench/ dual/ (dual in batch 2)
  wifi/              Wi-Fi upload path
    portal/          v1 QR portal, was the root files (batch 2)
    cli-probe/       (batch 1)
    m-apps/ phase2/ phase3/ phase35/  (batch 2, from rust-poc/)
    upstream-probe/  (batch 2)
  recovery/          recovery region, compatibility and transport research
    lab/ hub/ historical-scripts/ m60-transport/ FM1-Analyzer.html boot-compression.py
  tidepool-bt/       README.md (was BT-README.md), checks/
  docs/              unchanged layout
  scratch/           unchanged, gitignored
```

The root `LICENSE`, `LICENSES/` and `NOTICE.TXT` stay at the root and cover the whole tree. `upstream-probe/` keeps its own copies.

## Batch 1 move map (now)

| From | To |
| --- | --- |
| `m50-receiver/` | `ble-boot/m50-receiver/` |
| `m50-profile/` | `ble-boot/m50-profile/` |
| `m53/` | `ble-boot/m53-boot/` (subfolders unchanged) |
| `m59/rf/` | `ble-boot/m59-rf/` (flattened, it is the only subfolder) |
| `m61/` | `ble-boot/m61-joint/` |
| `m66/` | `ble-boot/m66-joint/` |
| `m67/` | `ble-boot/m67-expand/` |
| `m68/` | `ble-boot/m68-peripheral/` |
| `m71/` | `ble-boot/m71-play/` |
| `m72/` | `ble-boot/m72-asm/` |
| `m73/` | `ble-boot/m73-fused/` |
| `m74/` | `ble-boot/m74-rf-stream/` |
| `radio-sizing/` | `ble-boot/sizing/radio/` |
| `slim/` | `ble-boot/sizing/slim/` |
| `bench/` | `ble-boot/sizing/bench/` |
| `m60/` | `recovery/m60-transport/` |
| `recovery-lab/` | `recovery/lab/` |
| `hub/` | `recovery/hub/` |
| `historical-scripts/` | `recovery/historical-scripts/` |
| `FM1-Analyzer.html`, `boot-compression.py` | `recovery/` |
| `cli-probe/` | `wifi/cli-probe/` |
| `BT-README.md` | `tidepool-bt/README.md` |
| `checks/` | `tidepool-bt/checks/` |

## Batch 2 move map (after M70-1 and M76 land)

| From | To |
| --- | --- |
| `portal.patch http.rs tcp.rs wire.rs index.html qr.rs qrtest.rs template.in host.rs test.mjs test.py check.py gen.py launch.py size.txt results.txt wifi.example.txt` | `wifi/portal/` |

Root `launch.py` was deleted by M70-1; the one launcher is `rust-poc/phase2/launch.py`, which moves with phase2 to `wifi/phase2/`. Also fix the "One launcher" line in `AGENTS.md`. M76 is still in design and not a blocker; its docs, if any, land later and follow the new layout.
| `rust-poc/backup/` | `wifi/m-apps/` |
| `rust-poc/phase2/ phase3/ phase35/` | `wifi/phase2/ phase3/ phase35/` |
| `rust-poc/ble-study/` | `ble-boot/ble-study/` |
| `rust-poc/dual/export/` | `ble-boot/sizing/dual/` |
| `upstream-probe/` | `wifi/upstream-probe/` |
| `docs/research/m50-profile.md` | `docs/research/packed-function-profile.md` |
| `docs/research/m50-receiver.md` | `docs/research/gatt-receiver-comparison.md` |
| `docs/research/m53-results.md` | `docs/research/independent-boot-results.md` |
| `docs/research/m73-play.md` | `docs/research/fused-play-image.md` |
| `docs/research/m74-hardware.md` | `docs/research/wl82-rf-hardware.md` |
| `docs/development/m53-boot.md` | `docs/development/independent-boot-plan.md` |

`.gitignore` adds `wifi/portal/wifi.txt` and `wifi/portal/recovery.app`, and keeps the root `wifi.txt` rule. The user moves their own `wifi.txt` once. Untracked toolchains (`rust-poc/pi32v2-llvm`, `scratch/tc`) are not moved. Fix scripts that point at `rust-poc/pi32v2-llvm` to the path the M70-1 handoff names.

## Path rewrite rules

Scripts run from the experiment root and name folders literally (`m53/boot`, `m68/ll/ll.c`, `Path('m61/link/joint.py')`). C sources include siblings relatively (`../m68/link/full.c`).

- Rewrite root-relative prefixes per the map, longest name first (`m50-receiver/` before `m50`). Match only at a path start: `(^|[^A-Za-z0-9_./-])m53/`.
- Relative `../mNN/` stays one level deep because the whole chain moves together. Only the folder name changes (`../m68/` → `../m68-peripheral/`).
- Keep `scratch/` output names (`scratch/m53/...`, `scratch/m45`, `scratch/B`). Paths that climb to scratch gain one `../`, for example `ble-boot/m53-boot/boot/smoke.rs` → `../../../scratch/m53/boot/raw`.
- Existing broken references to bundle paths (`../../ram/build`, `../../tp/base`) stay as they are. Do not fix them here.
- Use `git mv` so history follows.

## Parts and ownership (each batch)

**Part A: moves and code paths.** Owns every file inside a moved folder, including that folder's own Markdown links. Does the `git mv`s and rewrites paths in scripts, C, Rust and Python.

**Part B: indexes and docs.** Owns `README.md`, `AGENTS.md`, `docs/**`, `../README.md` (experiments index) and the new `ble-boot/README.md`, `ble-boot/sizing/README.md`, `wifi/README.md`, `recovery/README.md`. In batch 2 it also writes `wifi/portal/README.md`.

- Root `README.md` becomes a short topic index: what each folder holds and where to start. The per-mission sections (M60 is duplicated) move into `ble-boot/README.md` as one line per mission in mission order, with the headline number. In batch 2 the USB/Wi-Fi steps 1-5 move to `wifi/portal/README.md`.
- `AGENTS.md`: update the paths (`rust-poc/backup` → `wifi/m-apps`, `upstream-probe/`, licence note). Add: "New mission folders go in the matching topic folder as `mNN-topic/`."
- Fix every relative link in `docs/**` to the new paths. Add the decision to `docs/decisions/README.md` and this plan to `docs/development/README.md`.

Both parts work from the fixed map above, so they run in parallel. Part B touches no file inside a moved folder.

## Checks

1. Before moving, on the base commit, run every host-only test that works without the PI32v2 toolchain and save the output. That covers the `test_*.py` unittests, `*/test.sh` host builds, `node test.mjs` with `./host`, and `m60/test_compare.py`. If `scratch/tc` exists (M70-1), also run `m71/run.sh`, `m73/run.sh` and `m74/run.sh` with `TOOLCHAIN` set.
2. After moving, rerun the same set from the new paths. The output must match apart from path strings.
3. `git grep -nE '(^|[^A-Za-z0-9_./-])(m5[0-9]|m6[0-9]|m7[0-4]|radio-sizing|recovery-lab|cli-probe|rust-poc)/' -- .` finds nothing outside `docs/development/handoff-2026-12-20.md` and this plan.
4. A Markdown link check over the experiment finds no broken relative links.
5. `git status` shows no stray or untracked tracked-looking files. Nothing in `scratch/` is committed.

Commits, one per part: `refactor(fm1-ram-portal): group mission folders by topic`, then `docs(fm1-ram-portal): index the topic layout`. Batch 2 uses the same subjects with "move Wi-Fi files". These are not feat or fix commits, so they need no changelog note.

## Out of scope

Deleting or archiving any mission folder, renaming `scratch/` outputs, fixing old broken bundle paths, and changing any code behaviour.
