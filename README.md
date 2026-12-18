# project-fm1

Real-time generative music engine for the M-VAVE FM1 FM synthesizer, controlled over BLE MIDI.

## Why

What problem this solves and who it is for.

## Status

A prototype MIDI CLI is available. The generative engine is still planned.

## Getting started

Install [uv](https://docs.astral.sh/uv/) and connect the FM1 over Bluetooth MIDI in macOS Audio MIDI Setup. From the repository root, run:

```sh
uv run fm1.py list
uv run fm1.py listen --secs 3
uv run fm1.py note 60 --vel 100 --dur 1 --ch 1
uv run fm1.py chord 60 64 67
uv run fm1.py pc 0
uv run fm1.py cc 1 0 --ch 1
uv run fm1.py send 80 3C 00
```

Use `--port` to override the `FM-1_BLE` substring, `--gap-ms` for spacing (35 ms) and `--tail` for listening after sends (0.5 s). TX and RX appear on stdout and append to `logs/midi.jsonl`. Press Ctrl-C to stop an open-ended listener.

`send` takes one hex message. Check [parameter ranges and safety limits](docs/research/fm1-midi-protocol.md) first. Only use `--force` for independently verified safe SysEx. Known FM1 update and bulk messages remain blocked.

## Contributing

Ideas and fixes are welcome. Start with the [docs](docs/README.md); [AGENTS.md](AGENTS.md) lists the conventions for commits and branches.

## License

See [LICENSE](LICENSE).
