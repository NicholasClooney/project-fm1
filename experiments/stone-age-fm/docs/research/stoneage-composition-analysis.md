# StoneAge composition analysis

Summary: how the town (sabgm_t1) and battle (sabgm_b0) loops are built as music, read from Demucs stems transcribed with Basic Pitch, plus rougher notes on five battle tracks and two dungeon tracks. The abstract rules are in [profiles/stoneage-grammar.json](../../profiles/stoneage-grammar.json). Statistics only, no transcriptions are stored.

## Method and confidence

`tools/transcribe_stems.py` turns the bass, other and vocals stems into note lists (Basic Pitch ONNX) and the drums stem into kick, snare and hat onsets by spectral band. `tools/analyze_composition.py` quantises to sixteenths at a fixed BPM from the loop start and reports per-layer statistics, bass roots per half bar, progression n-grams, lead interval cells, drum bar masks and bar-similarity form. Stems and transcripts stay in gitignored `scratch/`.

- Town and battle: high confidence on tempo, form, bass cells and harmony, medium on drums, low on lead pitches (the "vocals" and "other" stems both hold synth lead, and chords bleed into them).
- Other battle and dungeon tracks use `beats.json` tempos, which are often a 150 BPM default, so their grids and bar patterns are low confidence. Treat them as hints.
- Keys are interpretations. Check by ear before relying on a mode.

## Town (sabgm_t1)

- **Key and tempo.** D major, 100 BPM, 4/4. The lead leans on D, B, G and A, so it is major pentatonic with the fourth. The bass sits on G, A and E, so harmony reads as IV, V and ii over a D tonic.
- **Form.** 22 bars after the loop start at 9.6 s, in three parts: an 8 bar sparse intro (bass riff only, a held G and a few high pings), a 8 bar groove where the lead and chords enter, and a thinning tail where everything drops away to a single held tone before the loop. Bar similarity has period 2, so material moves in two bar units, with sections at bars 8 and 17.
- **Harmonic rhythm.** One chord per bar, alternating two chords: D with G (I and IV) in the groove, and E with G and A with G in the intro (ii-IV, V-IV). Changes are slow compared with the busy surface.
- **Bass.** Two cells. The intro riff plays on the second and fourth sixteenth of beat one, then a held fifth-ish note near beat two (`.x.x....`). The groove cell is a low pedal then a run of eighth-note pulses in the second half of the bar (`.x.x.....xxxxx..`), walking root, seventh, root, fifth. Register MIDI 35 to 45, mostly offbeat (79%).
- **Lead and motifs.** About four notes per bar when present, 36% of bars silent. Median length about a third of a beat, so short tinkling notes. Contour is repeated-note heavy (a repeat is the most common step), with two-to-seven semitone steps and jumps of an octave or more produced by the instrument switching, not by the tune. A short upper figure (up, down, repeat, then leap down to a held tone) returns every two bars: repetition with a changed ending, not development.
- **Drums.** Kick on `x..x...x.x.x....` (three-four offbeat hits), snare busy and loose, hats sparse and mostly on the beat, with a late bar-end hit.
- **Layers.** Bass: synth or picked bass. Lead: bright electric piano or mallet. Chords: sustained pad or organ, long notes (2 to 4 beats). Percussion: drum machine. The instrument tagger agrees (synthesizer, bass, electric piano, drum machine).

## Battle (sabgm_b0)

- **Key and tempo.** G minor, 160 BPM (beat tracker says 158), 4/4.
- **Form.** About 32 bars, A A B A' in 16, 8 and 8 bar blocks. A is a two-bar vamp of I minor then bIII (G minor, B flat) repeated, the fourth bar of each phrase ending with a bIII to IV step (`B flat` to `C`) as a pickup. B moves to iv and v (C, D) alternating, then falls through the leading tone to bVII. The last block returns to the vamp with a bass dip to V.
- **Harmonic rhythm.** One chord per bar in A, half-bar changes in B (iv, v, iv, v), so B feels twice as busy.
- **Bass.** Driving eighths on one note per bar. The G bar is `x...x.x...x.x.x.` (long root, pickup into the next bar on the last eighth), the B flat bar is `..x...x.x.x.x.x.` eighths. Register MIDI 31 to 38, a very narrow low pedal. Degrees are almost all root and third.
- **Lead.** Enters at bar 8 with a rapid repeated-note flutter on two high notes, a minor third apart (B flat, C an octave plus two up). Intervals are mostly 0, plus or minus two and plus or minus three semitones, so it is a trill-like ornament over the bass, not a tune.
- **Drums.** Kick with syncopation (`x.....x...x.....`, `x...x.x.x.x.....`), snare on a late beat (`............x...`) with a backbeat variant, hats on quarter notes. Energy comes from bass eighths and tempo, not drum density.
- **Layers.** Bass: low synth. Lead: bright organ or brass flutter (a guess from the stems, unverified by ear). The "other" stem mostly doubles the bass an octave up.

## Field and dungeon (f1, f2, d2; stems for all 26 tracks now exist)

- **Field (f1 F minor, f2 G major, 120 BPM, reliable beats).** 8 bar period. f1 alternates i and iv in 2 bar halves with a v lift; f2 holds I for 8 bars, then a half-bar run IV, iii, ii, V, then I, IV, V. Bass and accompaniment are dense (8 to 18 notes per bar): a sixteenth or eighth-note ostinato that steps root, root, fourth, fourth, fifth. Lead repeats notes. Drums are light and syncopated (kick on beat 3, off-beat hats). This is the busiest scene on the surface and the slowest in harmony. f0 has an unstable beat (irregularity 0.88), so ignore its grid.
- **Dungeon (d2 C minor, about 91 BPM).** i and bVII only, a drone with a one-beat colour chord. Very dense upper texture (about 30 notes per bar, arpeggio or tremolo), hats only, kick rare.

## Other towns (t0, t2 to t12, from part A MIDI, low confidence)

Converted with `tools/midi_to_transcript.py`. Tempos range 81 to 130 BPM (half-time of the tracker's value when above 150), about half major and half minor. Most bars sit on a held tonic with an occasional fourth or flat seventh, so t1's constant I/IV alternation is the busy end of the range. Lead density is high (4 to 15 notes per bar), kicks are sparse offbeats (`.x..xx..xx..xx.x` in t2). t11 and t12 are jingle-length (2 to 3 bars). The grammar's town tempo, mode weights and tonic-heavy loops follow this.

## Other tracks (low confidence)

- **b1:** major-leaning, 4 bar chords on the tonic, a step below and a minor third above, form in 8 bar blocks. Bass quarter-note pulses (`x...x...x...x...`).
- **b3, b4, d1:** mostly a tonic drone (nine in ten bars on one root) with a late move to the flat seventh. Long forms of 50 to 60 bars with an uneven section structure.
- **d0:** slow chord movement between the fifth, second and tonic area, period 8 bars, bass on single offbeats (`...x........x...`).
- **b2:** too sparse in the bass stem for a reliable reading.

## Rules the grammar takes from this

1. One chord per bar, two alternating chords, with half-bar changes only for a lift section.
2. Bass: one pitch per bar, eighths or offbeat cells, narrow low register, ends with a pickup into the next bar.
3. Lead: repeat first, steps second, leaps rare. Develop by repeating with a changed ending.
4. Form: sparse intro, groove, a contrast block, back to the groove. Layers enter in that order (bass, drums, chords, lead).
5. Field: eight bar blocks, ostinato bass and arpeggiated accompaniment, light drums.
6. Battle is faster, minor and more percussive. Town is major, brighter and sparser. Dungeon is a drone with a slow contrast.

## Reproduce

```sh
mkdir -p scratch/transcripts
python tools/transcribe_stems.py ../../scratch/stems ../../scratch/transcripts sabgm_t1 sabgm_b0
python tools/analyze_composition.py ../../scratch/transcripts sabgm_t1 100 9.598277 2 major
python tools/analyze_composition.py ../../scratch/transcripts sabgm_b0 160 0 7 minor
```

Stems come from Demucs on the legacy music (see [stoneage-style-profile.md](stoneage-style-profile.md)). Run with the Basic Pitch environment, as in that doc. Run `python3 -m unittest tools.test_stoneage_grammar` after editing the grammar.
