# Changelog

## Ambient engine preview

`v0.2.0` · 2026-12-18 · Feature

- Play a slow, evolving soundscape with `uv run engine.py` or preview its MIDI schedule offline with `--dry-run`.
- Set the duration with `--secs` and repeat a piece with `--seed`. Live playback still needs a listening check on the FM1.

## Play and monitor the FM1 from the terminal

`v0.1.0` · 2026-12-18 · Feature

- Run `uv run fm1.py` with list, listen, note, chord, pc, cc or send to inspect ports and control a connected FM1.
- Capture timestamped MIDI traffic in `logs/midi.jsonl`. Known firmware and bulk transfers are blocked.
