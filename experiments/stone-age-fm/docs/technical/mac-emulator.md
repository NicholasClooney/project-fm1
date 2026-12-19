# Mac emulator backend

`engine.py --backend mac` renders the generated music on a Mac DX7-style emulator instead of sending it to the FM1. It lets you hear arrangements the FM1 cannot play today.

## Listen

```
uv run python engine.py --style stoneage --scene town --secs 60 --backend mac
uv run python engine.py --style stoneage --scene town --secs 60 --backend mac --wav town.wav
```

It renders offline, faster than real time, then plays the audio, or writes the WAV with `--wav`. The default `--backend fm1` and `--dry-run` are unchanged. `--dry-run` is ignored with `--backend mac`.

## How it works

- `engine.parts()` groups note events by MIDI channel into emulator parts. CC and program messages are dropped; the emulator only needs notes.
- With `--backend mac`, StoneAge emits bass on channel 1, lead on channel 2 and the broken-dyad pad on channel 3. Without it, everything stays on channel 1 as before. The score has no drum-like material, so there is no percussion part.
- `engine.CHANNEL_VOICES` maps each channel to a voice file in `voices/`. Space and EVE use `deep-organ` on one channel.
- Voice files are raw 155-byte VCED dumps in address order. The same file feeds the emulator (`load_voice`) and the FM1 RAM loader: `uv run python engine.py --voice-file voices/bass.vced` writes all 155 parameters to the FM1 (`organ.load_vced`, program 0 RAM, discarded by the next program change), or uses that voice for every part with `--backend mac`. The organ files are byte-identical to the `organ.py` variants (tested); EVE picks the seeded variant on both backends. `bass`, `lead` and `pad` are placeholder drawbar variants. Regenerate with `python voices.py`.
- The emulator module is `engine.EMULATOR` (`emu`), providing `render`, `play` and `write_wav` from M18 part A.

## What the FM1 can reproduce

- **Today (V15):** one voice at a time on one channel, 12 notes shared. The FM1 can play one channel's part, or alternate voices by section. It cannot sound bass, lead and pad as three instruments together.
- **Needs multitimbral firmware:** stock V16 adds eight parts, each with its own voice and channel, and 20 shared voices. Three simultaneous instruments become possible, set up on the device screen. Custom voices written over MIDI reach one part only. See [FM1 multitimbral limits](../research/fm1-multitimbral.md) and [custom firmware](../research/fm1-custom-firmware.md).

So the mac output is a preview of a multi-part arrangement, not what the FM1 plays now.

## API for MIDI playback (`lib/fm1-core/emu.py`)

- `emu.render_events(events, voices, seconds=None, sr=44100, default=None)`: `events` is a stream of `(t_seconds, channel, "on"|"off", note, velocity)`; `voices` maps MIDI channel 0-15 to a 155-byte voice (or a voice file path). A channel not in `voices` uses `default`, or is skipped when there is none. `seconds` defaults to the last event plus a 2 s release tail. Returns float32 `(n, 2)`.
- `emu.render_midi(path, voices, seconds=None, sr=44100, default=None)`: the same for a `.mid` file, read with `mido` (tempo changes honoured). Only notes are used; CC, bend and program changes are ignored. `emu.midi_events(path)` returns just the event list.
- Each channel becomes one part with its own voice, so the channel-9 drum track needs a voice too, or leaves silence.
- Tests: `test_emu.py::test_render_midi_and_events` builds a tiny MIDI in memory, no hardware or audio output.
