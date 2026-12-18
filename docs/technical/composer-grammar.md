# Composer grammar

Summary: the JSON schema `composer.py` reads to write an original piece. A grammar holds abstract rules and weights only (rhythm cells, interval weights, progressions, form shapes), never a transcribed melody. `profiles/stoneage-grammar.json` (part B) must conform. Every key is optional: `composer.py` fills a missing key from `DEFAULT_GRAMMAR`, so a partial grammar works.

All rhythm strings use `steps_per_bar` characters (default 16, one per sixteenth in 4/4): `x` an onset, `.` a rest. Weighted choices are objects `{"value": weight}` with positive numbers.

```json
{
  "name": "stoneage",
  "tempo_bpm": [92, 128],
  "steps_per_bar": 16,
  "forms": [{"sections": "AABA", "bars_per_section": [4, 8], "weight": 3}],
  "tonics": [38, 41, 43],
  "modes": {"minor": {"scale": [0, 2, 3, 5, 7, 8, 10], "weight": 3}},
  "progressions": {"minor": [[0, 5, 3, 4], [0, 3, 6, 4]]},
  "motif": {
    "length_bars": [1, 2],
    "rhythm_cells": {"x..x..x...x.x...": 3},
    "interval_weights": {"-2": 3, "-1": 5, "0": 2, "1": 5, "2": 3, "3": 1},
    "register": [60, 84],
    "develop": {"repeat": 3, "sequence": 3, "vary": 2, "invert": 1}
  },
  "bass": {"patterns": {"x.......x.x.....": 3}, "register": [28, 47], "fifth_chance": 0.25},
  "accompaniment": {"figures": {"arp_up": 2, "alberti": 2, "block": 1}, "register": [48, 67]},
  "percussion": {
    "kick":  {"x...x...x...x...": 3},
    "snare": {"....x.......x...": 3},
    "hat":   {"x.x.x.x.x.x.x.x.": 2},
    "fill_chance": 0.5
  },
  "layers": {
    "lead": {"channel": 0, "program": 80, "velocity": 88},
    "accompaniment": {"channel": 1, "program": 4, "velocity": 60},
    "bass": {"channel": 2, "program": 38, "velocity": 84},
    "percussion": {"channel": 9, "velocity": 80}
  }
}
```

## Keys

- `tempo_bpm`: `[min, max]`, a tempo is drawn between them.
- `forms`: weighted shapes. `sections` is a string of section letters (`AABA`); a repeated letter reuses that section's motif. `bars_per_section` is `[min, max]` and a piece is 16 to 32 bars in total. `weight` defaults to 1.
- `tonics`: MIDI pitches in the bass octave; only the pitch class matters for the lead and accompaniment.
- `modes`: name to `scale` (semitones above tonic, ascending) and `weight`.
- `progressions`: mode name to a list of loops. Each loop is scale degrees (0-based) of chord roots, one chord per bar, cycled over the section. Chords are triads stacked in thirds on the scale.
- `motif.length_bars`: motif length. `rhythm_cells` are one-bar onset patterns. `interval_weights` are steps in scale degrees between consecutive notes. `register` is the lead's MIDI range. `develop` weights how each later bar of a section derives from the motif: `repeat`, `sequence` (shift by whole scale degrees), `vary` (change one note or move one onset), `invert`.
- `bass.patterns`: one-bar onset patterns; each onset plays the chord root, or the fifth with `fifth_chance`.
- `accompaniment.figures`: `arp_up`, `arp_down`, `alberti`, `block` (sustained chord) or `pulse` (chord stabs on beats 2 and 4).
- `percussion`: weighted one-bar patterns for `kick`, `snare`, `hat`; the last bar of a section may get a snare fill with `fill_chance`. Plays on the `percussion` channel using GM notes 36, 38, 42.
- `layers`: output channel (0 to 15), GM `program` and base `velocity` per layer. One channel per layer.

## Scenes

`profiles/stoneage-grammar.json` adds an optional top-level `scenes` object: scene name (`town`, `battle`, `dungeon`) to a full grammar with the keys above. A scene's keys replace the top-level ones whole, and anything it omits falls back to the top level. Pick a scene by name, or use the top level as a blend.

## Notes for agents

- Keep rules abstract. A grammar derived from reference music stores counts and weights, not sequences, so no melody can be rebuilt from it.
- `composer.py` rejects a piece that matches a supplied reference (see [composer.md](composer.md)), so a too-narrow grammar (one rhythm cell, two intervals) will fail the originality check often. Give each table several entries.
