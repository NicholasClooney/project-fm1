# fm1-ram-portal agent notes

Repo-wide rules are in the root [AGENTS.md](../../AGENTS.md). Run everything from this folder with relative paths. Not a uv workspace member (Rust, C and plain Python scripts, no `pyproject.toml`).

- RAM only, with one exception: the [Wi-Fi flasher device test](docs/development/wifi-flasher-device-test.md) may write flash in three steps, each only after the user confirms on the spot ([decision](docs/decisions/2026-12-21-wifi-flasher-standalone.md)). Never flash otherwise. The FM1 stays off and untouched unless the user says otherwise. Build and package scripts: [tools/](tools/README.md).
- `wifi.txt` holds a real Wi-Fi password: never read, copy or commit it. Use `wifi/portal/wifi.example.txt`.
- The repo is public: no `recovery.app`, no binaries or build output. Rebuild from step 5 of [wifi/portal/README.md](wifi/portal/README.md).
- `LICENSE`, `LICENSES/` and `NOTICE.TXT` (MPL-2.0, Apache-2.0, OFL from upstream m-apps) stay at the root and cover the whole tree; `wifi/upstream-probe/` keeps its own.
- One launcher: `wifi/phase2/launch.py`. It patches the session key and the Wi-Fi config into `recovery.app` and finds M-Flasher in `/Applications/M-Flasher.app` or on `PATH`. The old root `launch.py` skipped the key, so a device test showed key `00000000` and every upload got 403. Device test scripts point at this launcher. Before writing or fixing a tool, search for an existing one and reuse it; never keep two copies.
- Flash and recovery-region analysis: [docs/research/layout-review.md](docs/research/layout-review.md).
- Record every idea the user raises in [docs/product/ideas.md](docs/product/ideas.md).
- Bundle hand-off and what was dropped: [docs/development/handoff-2026-12-20.md](docs/development/handoff-2026-12-20.md). Never commit `scratch/archives/` (music not cleared), `recovery.app`, `.bin`, `.fwsc` or images. `wifi/m-apps/` is a patched upstream m-apps tree: after editing it, sync `wifi/phase2/` and never re-apply `backup.patch`.
- Findings: [tp-diff](docs/research/tp-diff.md), [slim loader](docs/research/slim-wireless-loader.md), [hub screen](docs/research/hub-catalog-screen.md).
- Layout is by topic: `ble-boot/`, `wifi/`, `recovery/`, `tidepool-bt/`. New mission folders go in the matching topic folder as `mNN-topic/`. Plan and move map: [layout-reorg](docs/development/layout-reorg.md); decision: [layout by topic](docs/decisions/2026-12-20-layout-by-topic.md).
