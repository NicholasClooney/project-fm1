# Experiments

One folder per experiment, each with its own `README.md`, `AGENTS.md`, `docs/` and `pyproject.toml` (a uv workspace member, except where an entry says otherwise). One line per experiment.

- [stone-age-fm](stone-age-fm/README.md): generative Stone Age style game music for the FM1: composer, ambient engine, offline renderer and analysis tooling.
- [stone-age-fm-mk2](stone-age-fm-mk2/README.md): second Stone Age FM attempt, starting with a blind review page that calibrates an ear model.
- [fm1-ram-portal](fm1-ram-portal/README.md): RAM-only FM-1 lab grouped by topic (`ble-boot/`, `wifi/`, `recovery/`, `tidepool-bt/`): offline BLE boot image studies, recovery research and a Wi-Fi portal with a QR code of the device URL (Rust app patched onto m-apps, host tests, flash-layout note), plus the M35 bundle (Backup 02, slim loader sizing, Hub screen). Not a uv member.
- [stone-age-decode](stone-age-decode/README.md): decoding the Stone Age Online shortlist tracks into notes, parts and instruments, imported from a one-day handover (t1 v3.5 confirmed, t0 v2 unfinished). Audio, MIDI and note lists stay local and out of Git. A uv member on paper; `uv run` fails until the root workspace is fixed, so it uses a venv in `scratch/`.
- [stone-age-track-review](stone-age-track-review/README.md): compare Stone Age Online rebuilds by ear with synchronized instrument lanes, loops and timed comments.
