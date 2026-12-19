# Performance

`perform.py` plays composed multi-channel MIDI (from the composer, part C) through the M18 Mac emulator and renders it to a WAV without opening a window. It wraps `emu.py` and `voices.py` and edits neither.

```
python perform.py song.mid out.wav [--voice 0=lead] [--tail 2]
python perform.py song.mid --hardware     # lead layer only, on the FM1
```

- One channel is one layer and gets one 155-byte VCED voice from `voices/`, so every layer can be loaded into the FM1 by the organ loader.
- Voice choice, first match wins: `--voice CH=NAME` (0-based channel), then the track name (`bass`, `lead`, `pad`, `accompaniment`, `organ`), then register: lowest layer bass, highest lead, the rest pad. A lone layer is a pad. Channel 10 (drums) is skipped.
- The SMF reader handles tempo changes, running status and format 0 or 1, not SMPTE time. Only note on/off are performed.
- The mix is scaled to 0.95 only when it would clip; quieter mixes are left alone.
- `--hardware` is the fallback single-voice path: it keeps the lead layer on one channel and sends it with `engine.play` to `FM-1_BLE`, logging to `logs/midi.jsonl`.

## Dependencies and gaps

- Needs M18 (`lib/fm1-core/emu.py`, `voices.py`, `voices/`, numpy), landed on `main`.
- M15 recipes are not landed, so the voices are M18's placeholders (bass, lead, pad, deep-organ). Drop new `.vced` files in `voices/` and name them in `LAYERS` or `--voice`.
- The emulator is not the FM1: timbre is a DX7 approximation and events snap to 1.5 ms blocks.

Test: `python -m unittest test_perform` (offline, a few seconds).

End to end: `python composer.py --grammar profiles/stoneage-grammar.json --seed 3 --out out/c.mid && python perform.py out/c.mid out/c.wav`. The composer's percussion channel is skipped (no drum voice yet), so the WAV is lead, accompaniment and bass.

## Scenes and recipe voices

`python perform.py --scene town --seed 3 out.wav [--save-midi out.mid]` composes a piece of that scene (the grammar's `scenes` section merged over its top level, composer untouched) and performs it with the scene's own voice set. Scenes: `town`, `battle`, `dungeon`.

- `scene_voices.py` builds `voices/<scene>-<lead|accompaniment|bass|percussion>.vced` (155 bytes) from `profiles/stoneage-instruments.json`: per scene, the lead is the best-scoring lead instrument (confidence summed over that scene's tracks), the accompaniment the next keys or plucked instrument, plus bass and drums. Run `python scene_voices.py` after changing the profile or the builder; a test fails if the committed files drift.
- Each voice is DX7 algorithm 5. OP6 (feedback from the recipe) modulates OP5; OP2 modulates OP1 as a detuned or high-ratio (1:14 tine) second stack. Ratio, index and envelope words in the recipe set operator ratio, modulator level and EG rates. The numbers are rough readings of recipe text, not a fitted match, and not listened to by the author.
- Drums are a pitched FM voice. `perform.py` moves kick, snare and hat to low, middle and high notes (`DRUM_NOTES`) so one voice can tell them apart. Expect rough drums.
- Scene renders are normalised to a 0.8 peak for listening.
