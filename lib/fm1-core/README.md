# fm1-core

Shared FM1 code, a uv workspace member imported by the experiments.

- `fm1.py`: BLE MIDI driver and command line for the FM1.
- `emu.py`: offline DX7 emulator. Its C++ core is vendored in `third_party/msfa` and compiled on first use into `build/` (gitignored; needs the Xcode command line tools).
- `test_emu.py`: emulator tests. Run `uv run python -m unittest test_emu` from this folder.

## Driver commands

From this folder (or with the path `lib/fm1-core/fm1.py` from anywhere):

```sh
uv run fm1.py list
uv run fm1.py listen --secs 3
uv run fm1.py note 60 --vel 100 --dur 1 --ch 1
uv run fm1.py chord 60 64 67
uv run fm1.py pc 0
uv run fm1.py cc 1 0 --ch 1
uv run fm1.py send 80 3C 00
```

Use `--port` to override the `FM-1_BLE` substring, `--gap-ms` for spacing (35 ms) and `--tail` for listening after sends (0.5 s). TX and RX appear on stdout and append to `logs/midi.jsonl` in the working directory. Press Ctrl-C to stop an open-ended listener.

`send` takes one hex message. Check [parameter ranges and safety limits](../../experiments/stone-age-fm/docs/research/fm1-midi-protocol.md) first. Only use `--force` for independently verified safe SysEx. Known FM1 update and bulk messages remain blocked.
