# Level and space for the high FM layer (round 4)

Summary: round 3 feedback said no layer had the volume or the airy quality (空灵) of the original on the high notes. `candidates/space.py` fits the layer level to the original's >1 kHz energy and adds reverb and delay; `candidates/search_space.py` searches the space parameters; `candidates/build_round4.py` builds round 4 on the c06 anchor with notes fixed (cleaned transcription, midi >= 66).

## Level

Closed form: gain g so that the layer's energy above 1 kHz, inside the note spans (+0.3 s tail), equals that of the Demucs `other` stem of the window. The old whole-mix RMS match (0.6 of the anchor RMS) already put the c11 layer at 0.82 of the stem's high-band amplitude (-1.7 dB), so the loudness gap of round 3 is small by this measure. The gap the user hears is more likely the missing tail and the voice (muddy c11, harsh searched voice). The stem still holds Dry and bleed, so the target is an upper bound. Round 4 therefore also has +6 dB variants.

## Space

Reverb (synthetic noise IR: pre-delay, RT60, wet as wet RMS over dry RMS, high-shelf on the tail above 4 kHz) and a feedback delay. `search_space` runs a seeded random start then a mutation loop, refits the level after each point, and scores anchor + layer against the original with the `candidates.search` objective (a distance, not "% restored"). Results cache in `scratch/search_space/<tag>.jsonl`; `fm1` searches only FM1 parameters, `free` also pre-delay and shelf. Both converged on the bounds (RT60 0.3 s, delay 0.42 s, feedback 0.6, delay wet 0.6): the objective rewards delay-like energy and does not value a long tail, so round 4 adds hand-set long hall and airy presets next to the searched ones. Loss: dry 0.88, searched 0.67.

## What the FM1 can reproduce (from [fm1-midi-protocol.md](../../../stone-age-fm/docs/research/fm1-midi-protocol.md), effects channel CC 0 to 23). All unverified on hardware.

| searched parameter | FM1 | note |
|---|---|---|
| reverb RT60, wet | CC 6 decay, CC 7 mix (0 to 100), space type CC 5 (room, hall, plate) | mapping of the numbers to seconds not measured |
| delay time, feedback, wet | CC 10 rate, CC 9 decay, CC 11 mix | same |
| brightness | CC 2 filter cutoff | not used in round 4 (voice brightness only) |
| pre-delay, tail high-shelf | none | candidates using them are labelled NOT on FM1 |

Effects reset on program change, so a device version must resend them.

## Run

```
uv run python -m candidates.build_round4 --minutes 3   # searches (cached), builds scratch/rounds/round4/candidates
uv run python -m review --round 4 --port 8032
uv run python -m unittest candidates.test_space
```
