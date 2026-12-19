# Round 3 ratings

Summary: round 3 put the same FM layer on the c06 anchor and varied only the notes (V7, raw and cleaned transcription, all notes or midi >= 66) and two voices. All nine candidates were rated 1 to 3; the best, r3-06 (c11 voice, cleaned notes, midi >= 66), got 3 and "muddy". The user's comment points to level and space, not note choice. Raw data (gitignored): `scratch/rounds/round3/{results,mapping}.json`.

| id | slot | layer | rating | tags |
|---|---|---|---|---|
| r3-06 | E | c11 voice, cleaned notes, midi >= 66 (10 notes) | 3 | good groove, muddy |
| r3-02 | H | c11 voice, V7 Air notes (8) | 2 | good groove, muddy |
| r3-03 | D | c11 voice, raw other notes (50) | 2 | good groove, muddy |
| r3-04 | B | c11 voice, cleaned other notes (47) | 2 | good groove, thin |
| r3-05 | I | c11 voice, raw notes, midi >= 66 (12) | 2 | good groove, muddy |
| r3-07 | C | searched voice, V7 Air notes | 1 | good groove, harsh |
| r3-08 | G | searched voice, raw notes, midi >= 66 | 1 | good groove, harsh |
| r3-09 | F | searched voice, cleaned notes, midi >= 66 | 1 | good groove, harsh |
| r3-01 | A | anchor c06 only, no layer (control) | 1 | good groove |

## User's words

> all of them doesn't have the volume or 空灵 (airy) like the og for higher frequency notes, hard to judge/compare

## Diagnosis

- Note choice barely moves the rating (V7, raw and cleaned all land at 2); the voice does: c11 reads muddy, the searched voice harsh. Everything keeps the groove because the anchor carries it.
- The layer was level-matched by whole-mix RMS (0.6 of the anchor RMS). The original's high notes are loud in the band above 1 kHz, where a dark voice at that RMS is far quieter, so every candidate sounds smaller than the reference. 空灵 is also space: the original has a long, bright tail that the dry FM render lacks.
- Plan for round 4: fit the layer level to the original's high-band energy, add reverb and delay (parameters the FM1 has), vary brightness. See [level-and-space.md](../technical/level-and-space.md).
