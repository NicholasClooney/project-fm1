# project-fm1

Music experiments for the M-VAVE FM1 FM synthesizer, controlled over BLE MIDI, with the shared code they build on.

## Layout

- [lib/](lib/fm1-core/README.md): shared code. `fm1-core` holds the FM1 BLE MIDI driver (`fm1`) and the offline DX7 emulator (`emu`).
- [firmware/](firmware/README.md): custom FM1 firmware; Tidepool as a squashed subtree. Clone with `--recursive`.
- [experiments/](experiments/README.md): one folder per experiment, each with its own README, docs and tests.
- [docs/](docs/README.md): repo-level docs (development workflow, decisions).

## Status

Prototype. The first experiment, [stone-age-fm](experiments/stone-age-fm/README.md), has a MIDI CLI, an ambient engine, a grammar driven composer and an offline renderer.

## Getting started

Install [uv](https://docs.astral.sh/uv/) and connect the FM1 over Bluetooth MIDI in macOS Audio MIDI Setup. This repo is a uv workspace; run an experiment from its own folder, for example:

```sh
cd experiments/stone-age-fm
uv run engine.py --dry-run --seed 7
```

The driver's commands and safety limits are in [lib/fm1-core](lib/fm1-core/README.md).

## Contributing

Ideas and fixes are welcome. Start with the [docs](docs/README.md); [AGENTS.md](AGENTS.md) lists the conventions for commits and branches.

## License

See [LICENSE](LICENSE).
