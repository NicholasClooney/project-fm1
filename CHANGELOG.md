# Changelog

## EVE plays the organ voice

`v0.9.0` · 2026-12-18 · Feature

- `--style eve` loads the organ voice (155 RAM writes, one second wait) before playing and restores program 1 then 0 on exit. `--eve-program current` skips the load.
- Chords are slower and sparser, with swells from velocity and layered attacks. The seed picks one of three unheard organ variants.

## New StoneAge village and battle loops

`v0.8.0` · 2026-12-18 · Feature

- Town builds from sparse calls at 100 BPM. Battle drives a low pulse at 160 BPM. Both generate original lines from per-track statistics.
- Preset and filter choices are pending hardware verification.

## Complete RAM organ voice

`v0.7.1` · 2026-12-18 · Fix

- Load the entire voice with individual parameter changes, wait one second and play one three-second chord.
- The FM1 panel envelope setting may still affect the sound.

## Temporary FM1 drawbar organ

`v0.7.0` · 2026-12-18 · Feature

- Run `uv run python -m tools.fm1_organ` to hear a sustained organ chord and return to program 0.
- Compare two registrations or isolate program 0 operators. Exact envelope timing remains unverified.

## StoneAge statistics across six scenes

`v0.6.0` · 2026-12-18 · Feature

- Compare all 26 mixes in profiles/stoneage.json, including spread, rhythm, pitch and harmony estimates. Existing playback settings stay unchanged.
- Lead, bass and phrase estimates come from mixed audio and remain approximate.

## EVE ambient style

`v0.5.0` · 2026-12-18 · Feature

- Play slow sustained chords, swelling bass pulses and sparse bright replies with `--style eve`.
- Use `--eve-program current` for an organ voice already loaded in RAM. Hardware audition is pending.

## Four original game music scenes

`v0.4.0` · 2026-12-18 · Feature

- Choose town, field, battle or dungeon with `--style stoneage --scene town`. Space remains the default.
- Each scene uses one factory sound. Hardware listening is still pending.

## StoneAge style analysis

`v0.3.0` · 2026-12-18 · Feature

- Compare four scene types in profiles/stoneage.json or analyze local mixes with tools/analyze_style.py.
- The engine still plays its existing ambient style.

## Fuller, steadier ambient playback

`v0.2.1` · 2026-12-18 · Fix

- Keep the pad overlapping through the end and limit playback to four simultaneous notes.
- Narrow note velocities and smooth filter changes. Listening on the FM1 is still pending.

## Ambient engine preview

`v0.2.0` · 2026-12-18 · Feature

- Play a slow, evolving soundscape with `uv run engine.py` or preview its MIDI schedule offline with `--dry-run`.
- Set the duration with `--secs` and repeat a piece with `--seed`. Live playback still needs a listening check on the FM1.

## Play and monitor the FM1 from the terminal

`v0.1.0` · 2026-12-18 · Feature

- Run `uv run fm1.py` with list, listen, note, chord, pc, cc or send to inspect ports and control a connected FM1.
- Capture timestamped MIDI traffic in `logs/midi.jsonl`. Known firmware and bulk transfers are blocked.
