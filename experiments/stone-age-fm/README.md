# stone-age-fm

Generative game music for the M-VAVE FM1 FM synthesizer, in the style of a Stone Age game soundtrack: a grammar driven composer, an ambient engine and an offline DX7 style renderer, plus the tooling used to analyse the reference music and fit FM voices to it.

## Status

Prototype. The composer, the offline renderer and the ambient engine work; the percussion work (M23 and M24) is paused, see [ideas](docs/product/ideas.md) and [research](docs/research/README.md).

## Getting started

Install [uv](https://docs.astral.sh/uv/). Run everything from this folder. The FM1 driver (`fm1`) and the emulator (`emu`) live in [lib/fm1-core](../../lib/fm1-core/README.md).

## Getting started with the FM1

Connect the FM1 over Bluetooth MIDI in macOS Audio MIDI Setup, then:

```sh
uv run python ../../lib/fm1-core/fm1.py list
uv run python ../../lib/fm1-core/fm1.py note 60 --vel 100 --dur 1 --ch 1
```

See the [driver notes](../../lib/fm1-core/README.md) for every command and the safety limits.

## Ambient engine

Preview two minutes of overlapping D drones, a continuous pad of suspended chord tones and occasional high notes without opening a MIDI port.

```sh
uv run engine.py --dry-run --seed 7
```

With the FM1 connected over BLE, run `uv run engine.py --secs 120 --seed 7` to play the same schedule. Omit the seed for a new piece. The engine limits playback to four simultaneous notes with a narrower velocity range. Filter cutoff moves in small steps between 26 and 46 while delay mix moves across held notes. Playback ends automatically or with Ctrl-C, releases notes, returns to program 0 and disables filter, reverb and delay.

## Composed scenes, offline

Write a scene to MIDI and render it with the emulator, no hardware needed:

```sh
uv run perform.py --help
```

Technical docs: [docs/technical](docs/technical/README.md).

## Tests

```sh
uv run python -m unittest discover -p 'test_*.py'
```
