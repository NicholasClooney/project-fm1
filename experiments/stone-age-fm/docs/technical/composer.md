# Composer

Summary: `composer.py` writes an original multi-channel MIDI piece from a [grammar](composer-grammar.md): form, motifs and their development, chords, then bass, accompaniment, lead and percussion. It can check the result against reference MIDI and retry until nothing matches. Same seed and grammar give the same file byte for byte.

```
python3 composer.py --grammar profiles/stoneage-grammar.json --seed 7 --out out/piece.mid
python3 composer.py --seed 7 --reference ../../scratch/transcripts --out out/piece.mid
```

Flags: `--grammar` (default: built-in `DEFAULT_GRAMMAR`), `--seed`, `--out`, `--reference` (a MIDI file or a folder searched for `.mid` and `.midi`), `--attempts` (default 20), `--max-overlap` (default 0.3). `python3 -m unittest test_composer` runs the tests.

## Pipeline

1. Pick a form (`AABA`, 16 to 32 bars), a mode, a tonic and a tempo.
2. Write one motif per section letter (1 to 2 bars: a rhythm cell plus a contour of weighted scale-degree steps), and pick a chord loop per letter.
3. Develop each section from its motif: the opening bars state it, later bars repeat, sequence, vary or invert it. Beats 1 and 3 lean toward chord tones. Each section ends on a chord tone; the piece ends on the tonic chord.
4. Bass: a one-bar pattern per letter on chord roots, with the odd fifth. Accompaniment: a figure per letter (arpeggio, alberti, block, pulse). Percussion: kick, snare and hat patterns with a snare fill at some section ends.
5. Write a format 1 MIDI file, one track and channel per layer (lead 0, accompaniment 1, bass 2, drums 9 by default; programs from the grammar's `layers`).

`compose(grammar, rng)` takes the random source, so tests inject `random.Random(n)`. `generate(grammar, seed, references)` uses `Random(seed * 1000 + attempt)` and records `(seed, attempt)` on the piece.

## Originality check

`check_original` compares the lead and bass against each non-drum channel of every reference file (the melody is the highest note at each onset). A piece fails when:

- a shared run of pitch intervals (transposition proof) spans 4 bars or more of our line, or
- 4 consecutive bars share identical onset rhythms (each bar with 3+ onsets, at least two different bars; bars are assumed to start at tick 0), or
- more than `--max-overlap` of our (interval, gap) 4-grams also occur in the references.

The accompaniment and drums are not compared: arpeggios and kit patterns are generic. The check is a heuristic for a prototype: it will not catch a reordered or heavily varied copy, and a narrow grammar fails the rhythm check often against references built from the same grammar. Only abstract rules belong in Git; transcriptions and audio stay in gitignored `scratch/`.

## Limits

- 4/4 only, one chord per bar, no modulation, no dynamics beyond a beat accent and small jitter.
- Section ends can use a dominant half cadence; there is no other harmonic planning.
- The reference reader handles standard MIDI files with running status and meta events, not SMPTE timing.
