# Round 1 ratings

Summary: round 1 held the c11 FM render fixed and varied one thing at a time against the anchor. The user rated only 4 of 10 candidates, and said the variants are hard to tell apart. Raw data (gitignored): `scratch/rounds/round1/{results,mapping}.json`; candidate notes in its `candidates/manifest.json`.

| id | slot | kind | note | rating | tags |
|---|---|---|---|---|---|
| r1-01 | H | control | anchor: c06, Mix7 without Air (copied sample-based control) | 3 | good groove |
| r1-03 | C | emu | variable brightness UP: harmonics 2,3,4 output level +15 vs c11 | 1 | - |
| r1-06 | B | emu | variable decay LONGER: Air note length x3.0 (c11 x1.5) | 1 | muddy |
| r1-09 | A | emu | variable layers FEWER: 3 of 6 operators (harmonics 0.5,1,1) | 1 | wrong notes, muddy, thin |
| r1-02 | I | emu | baseline c11 repro: organ-darker Air x1.5, bass Dry, synth drums | - | - |
| r1-04 | D | emu | variable brightness DOWN: harmonics 2,3,4 output level -20 vs c11 | - | - |
| r1-05 | E | emu | variable decay SHORTER: Air note length x0.75 (c11 x1.5) | - | - |
| r1-07 | G | emu | variable detune WIDE: operator detune alternating 14/0 (c11 about 7) | - | - |
| r1-08 | J | emu | variable detune NONE: all operator detune 7 (c11 spread 6-8) | - | - |
| r1-10 | F | emu | variable layers MORE: second Air part an octave up at half level | - | - |

## User's words

> okay most of them other than 8, has the right groove, all else lack in groove. if we are comparing different higher freq notes / voices, i'd recommend using better grove as base and just change. it's hard to tell the difference of them, they all sound similar and not good

"8" is ambiguous (page key 8 is slot H, the anchor, which was rated 3 "good groove", so it may mean r1-08); ask before relying on it.

## Readings

- Only the anchor r1-01 (c06 mix) got a decent rating (3, "good groove"). The rated FM variants got 1 (muddy, thin, wrong notes).
- The variants sound alike and lack groove: single-parameter changes on a bare FM render are not audible enough.

## Rules for round 2 and later (from main)

1. Every candidate is the anchor mix c06 with only the layer under test replaced or added. No bare FM renders.
2. Variants must be clearly audible: drop a candidate that correlates above about 0.98 with another, and space the parameters far apart.
3. Wrong notes first: after the Demucs and basic-pitch work, build the FM layer from the transcribed notes of the original stem, and put the V7 MIDI version next to the transcribed version in the same round.
