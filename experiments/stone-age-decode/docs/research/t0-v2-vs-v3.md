# t0 v2 against v3

Measured on 2026-12-24 after the user's ear preferred v2 to v3 as a whole and named the struck metal mallet part from bar 13 as v2's weak spot. No new version came out of this: it is an investigation with listening files.

**Ear verdict, 2026-12-24, after the measurements:** v3's mallet and plucked string over v2's drum layer still sounds worse than v2, although it scored higher (103.4% against 102.4%). So the drum layer is not the whole story: v3's two voices themselves sound worse than v2's, and the score misses it. See [Ear verdict](#ear-verdict). The answers below are corrected for it:

1. **v2 sounds better for two reasons: its drum layer, and its voices.** The measurements showed the first; the ear showed the second. v2 plays the original itself in bars 1 to 4 and 21 to 24 and keeps the real deep drum everywhere. v3 loops bars 1 to 4 for the whole track, swaps the deep drum for a synthesized one, and is 4 to 8 dB short from 430 Hz to 6 kHz in bars 21 to 28. v3's mallet also cuts every short note off, where the original lets it ring.
2. **The mallet melody is 23 notes; v3 has all 23 pitches, v2 has one outright wrong note and a cloud of semitone neighbours.** Four notes are struck below pitch and slide up in the original; v3 plays them flat, v2 fakes each with two notes. The voice is two detuned voices beating, not one tone with a tremolo.
3. **By the score, v3's plucked string helped, the drum layer hurt most, the mallet is right in pitch and wrong in ring, and lead and deep drum barely move.** By the ear, v3's mallet and plucked string together are a loss against v2's, whatever the score says.
4. **Next: find by ear which of the two v3 voices loses and why, then rebuild them, on v2's kind of drum layer.** No t0 v4 work starts before the user says so. See [What to do next](#what-to-do-next).

The tone score does not hear what the user hears. Every score below is a description, not proof. Wherever a score is printed: **higher is closer, 100% = original against its own repeat**.

## Sources and method

- Original: the lossless `sabgm_t0.wav` (22050 Hz, 8-bit), brought to 44.1 kHz. v2: the handover render and its parts. v3: the render and parts of `tools/t0_v3.py` on branch `m91-t0-instrument-split`. No review of v3 was read; v3's own build note was read for what it changed.
- Pitch check, the handover's single-overtone method: the note's fundamental through a 9 Hz wide filter, compared with the same position in the drum-only bar (bars 1 to 4, same place in the four-bar phrase). A note counts as there when the original is at least 8 dB above the drum-only bar.
- Note starts: the strongest spectral peak every 12.5 ms (46 ms window) from four semitones below the note to one above.
- Subtracting the drum-only bars from later bars does not isolate the pitched parts: nothing cancels above 150 Hz (the drums are not sample-identical from bar to bar). So the original has no "mallet alone" file, only a 430 to 1150 Hz filtered one.

## 1. Why v2 sounds better overall

### What each version uses as drums and percussion

| Bars | v2 | v3 |
|---|---|---|
| 1 to 4 | the original itself | the original high-passed at 165 Hz, plus the synthesized deep drum |
| 5 to 12 | the handover's rebuilt layer: slices of bars 1 to 4 put together step by step (bars 11 and 12 are bars 3 and 4 unchanged), real deep drum included | bars 1 to 4 looped and high-passed; bars 5, 6, 9, 10 take everything above 5 kHz from bar 3; synthesized deep drum |
| 13 to 20 | the same rebuilt layer below 3 kHz; above 3 kHz the original's bars 21 to 24, twice (these carry whoop overtones) | the same loop, plus one shaker stroke of bar 3 copied onto every beat above 2.9 kHz; synthesized deep drum |
| 21 to 24 | the original itself, whoops included | the same loop with beat strokes; synthesized deep drum; no whoops |
| 25 to 28 | the original's bars 21 to 24 again, plus 22 fitted notes | the same loop; synthesized deep drum; six mallet notes |
| 29 | the original's bar 1 | bar 1, high-passed, plus deep drum |

So in v2 12 of 29 bars are the recording itself or a straight copy of four of its bars, and all 29 keep the recorded deep drum. In v3 no bar is.

### Section by section, band by band

Level against the original (+ is louder) and the mean log-mel difference in dB (lower is closer). "Own repeat" is the original against its own repeat of the section, the best a rebuild can reach.

| Bars | Band | v2 level | v2 difference | v3 level | v3 difference | Own repeat |
|---|---|---|---|---|---|---|
| 1 to 4 | 30 to 165 Hz, deep drum | 0.0 | 0.01 | +0.4 | 2.77 | |
| | 165 Hz to 11 kHz | 0.0 | 0.02 or less | -0.2 to 0.0 | 0.38 to 1.90 | |
| 5 to 12 | 30 to 165 Hz | -0.2 | 1.68 | +0.3 | 2.97 | 1.83 |
| | 165 to 430 Hz | +0.5 | 3.53 | -0.2 | 2.23 | 2.55 |
| | 430 to 1150 Hz, lead | +0.2 | 4.74 | -0.3 | 4.12 | 4.67 |
| | 1.15 to 3 kHz | 0.0 | 4.91 | -1.0 | 4.86 | 4.90 |
| | 3 to 6 kHz | +0.2 | 3.65 | -0.4 | 4.08 | 2.97 |
| | 6 to 11 kHz, shaker | -0.1 | 2.12 | 0.0 | 2.84 | 2.13 |
| 13 to 20 | 30 to 165 Hz | +0.2 | 2.81 | +0.4 | 3.79 | 2.33 |
| | 165 to 430 Hz, plucked string | +0.7 | 4.46 | -1.3 | 4.78 | 3.57 |
| | 430 to 1150 Hz, mallet | +1.0 | 4.96 | -1.2 | 6.10 | 4.16 |
| | 1.15 to 3 kHz | -1.5 | 7.37 | -1.2 | 5.72 | 3.05 |
| | 3 to 6 kHz | +0.5 | 4.75 | -2.2 | 6.51 | 2.67 |
| | 6 to 11 kHz, shaker | +0.2 | 3.46 | +0.1 | 5.36 | 2.32 |
| 21 to 24 | 30 to 430 Hz | 0.0 | 0.2 | -0.7 | 3.8 to 4.1 | |
| | 430 to 1150 Hz | +0.1 | 0.35 | -3.7 | 10.30 | |
| | 1.15 to 3 kHz | 0.0 | 0.13 | -7.5 | 15.41 | |
| | 3 to 6 kHz | 0.0 | 0.00 | -4.7 | 11.04 | |
| | 6 to 11 kHz | 0.0 | 0.00 | 0.0 | 6.28 | |
| 25 to 28 | 430 to 1150 Hz | +0.3 | 2.90 | -3.0 | 9.87 | |
| | 1.15 to 3 kHz | +0.3 | 2.19 | -1.6 | 15.01 | |
| | 3 to 6 kHz | -1.6 | 2.23 | -6.1 | 11.60 | |

Reading it:

- **Bars 1 to 4.** v2 is the original. v3 already differs in the opening the user calls fine: the synthesized deep drum is off by 1.6 dB per sixteenth on average and up to 6.0 dB (36 to 84 Hz), and the highs differ because the loop is filtered.
- **Bars 5 to 12.** Close to a draw. Both use the same lead. v3 is a little further off below 165 Hz and above 3 kHz.
- **Bars 13 to 20.** v3 is closer only from 1.15 to 3 kHz, where its plucked string fills what v2 lacks. Everywhere else v2 is closer: the mallet band, and most of all above 3 kHz, where v2 has the original's own highs and v3 a copied shaker stroke that is 2.2 dB short.
- **Bars 21 to 28.** The largest gap. v2 is the recording; v3 is the intro loop, 4 to 8 dB short from 430 Hz to 6 kHz. Loudness of the whole section: v3 is 1.4 and 1.1 dB under the original.

The whoops were dropped on the user's decision, so the gap in bars 21 to 28 is wanted in kind. In size it is what makes v3 sound thinner than v2 for 8 of 29 bars.

## 2. The mallet part

### The melody in the original

23 notes in bars 13 to 20, every one at least 12 dB above the drum-only bar:

| Bar | Notes (beat) |
|---|---|
| 13 | C6 (1), Bb5 (3), G5 (3.5), F5 (4), E5 (4.5) |
| 14 | C5 (1) |
| 15 | E5 (1), F5 (3), D5 (3.5), Bb4 (4) |
| 16 | C5 (1) |
| 17 | C6 (1), Bb5 (3), G5 (3.5), F5 (4), G5 (4.5) |
| 18 | E5 (1) |
| 19 | C5 (1), Bb4 (3), D5 (3.5), F5 (4), Bb4 (4.5) |
| 20 | C5 (1) |

Bars 25 and 26 add Eb6 (1), C6 (3), Bb5 (3.33), F5 (4.25), E5 (4.62) and a long C5; all six stand 8 to 20 dB above the same place in bars 21 and 22.

Four notes are struck below pitch and slide up. The strike is the loud part:

| Note | Time | What the original does |
|---|---|---|
| bar 13 beat 4, F5 | 31.22 s | struck on E5 (20 cents flat), reaches F5 after about 0.1 s |
| bar 16 beat 1, C5 | 36.73 s | struck on A4, reaches C5 after about 0.1 s |
| bar 18 beat 1, E5 | 41.63 s | struck on D5 at +3 dB, holds it 0.08 s, reaches E5 after 0.14 s; the E5 then sits at -9 dB |
| bar 20 beat 1, C5 | 46.52 s | struck near A4 and Bb4, reaches C5 after about 0.2 s |

The other 19 notes start 10 to 20 cents flat and settle within about 40 ms.

### Wrong notes

Levels are dB against the track's loudness, measured in the part alone.

**v3** (23 notes in bars 13 to 20): no wrong pitch class. The four slide notes are played at the final pitch from the start, so the struck pitch is missing:

| Time | v3 plays | Should be |
|---|---|---|
| bar 13 beat 4, 31.22 s | F5 | E5 sliding up to F5 |
| bar 16 beat 1, 36.73 s | C5 | A4 sliding up to C5 |
| bar 18 beat 1, 41.63 s | E5 at -6 dB | D5 at +3 dB sliding up to E5 at -9 dB |
| bar 20 beat 1, 46.52 s | C5 | A4/Bb4 sliding up to C5 |

**v2** (289 fitted notes in bars 13 to 20 on one voice; 53 at -10 dB or louder). The melody is mostly there, and the slides are faked with two notes each (E5 then F5, D5 then E5, Bb4 then C5). Its wrong notes:

| Time | v2 plays | Should be |
|---|---|---|
| bar 15 beat 3.5, 35.81 s | **C#5 at -3 dB, no D5** | D5 |
| bar 19 beat 3.5, 45.58 s | C#5 at -9 dB beside the right D5 | D5 only |
| bar 17 beat 4, 41.01 s | F#5 at -9 dB beside the right F5 | F5 only |
| bar 14 beat 1, 31.83 s | B4 at -10 dB beside the right C5 | C5 only |
| bar 15 beat 3, 35.50 s | E5 at -12 dB beside the right F5 | F5 only |
| bar 13 beat 4, 31.21 s | Eb5 and F#5 at -13 and -14 dB around the E5 | E5 sliding to F5 |
| bar 16 beat 1, 36.79 s | C5, 0.07 s late, no struck A4 | A4 sliding up to C5 |
| bar 18 beat 1, 41.64 s | Ab5 at -14 dB with the D5 | D5 sliding to E5 |

Beyond these, of v2's 230 notes at -17 dB or louder in bars 13 to 20, 80 are either 6 dB weaker in the original or less than 8 dB above the drum-only bar there. 35 of the 80 are below Ab4 (C4, D4, E4, F4, F#4, Eb4, G4), where v2's mallet voice stands in for the plucked string and the test is weak because the hand drums are loud; the loudest are F#4 at -5 dB (bar 15 beat 4.5, the original has F4) and C4 at -7 dB (beat 3 of bars 15 and 19, 8 dB too loud). The rest are quiet neighbours of melody notes (Ab5, A5, D6, F6, Eb5). The full list is in `t0/v2-vs-v3/notecheck.json`. The semitone neighbours (C#5 with D5, F#5 with F5, B4 with C5) are what an automatic fit adds, and they are the likeliest reason the part sounds far off in pitch.

### The voice

Single notes in the original against each version's part alone.

| | Original | v2 | v3 |
|---|---|---|---|
| Tuning | two voices, about 6 cents flat and 3 cents sharp, equal level | one voice, 0 cents | one voice, +4 cents |
| Pulse | the two voices beating: 4.4 and 6.1 Hz on the two C6, 1.7 and 2.4 Hz on the two C5, 2.4 Hz on E5; dips 17 to 22 dB deep in mono; the pitch wobbles 5 to 35 cents with it | none (0.3 to 4 dB) | level tremolo 11 dB deep, 4.7 Hz on C6, 2.4 Hz on C5, 3.0 Hz on E5; no pitch wobble |
| Stereo | on C5 (bar 14) the flat voice is left and the sharp one right; on E5 the other way round; on C6 both are in both channels | centre | centre |
| Attack (10 to 90 %), measured | 17 to 19 ms on Bb5 and C6, 22 to 38 ms from C5 to G5 | 11 to 15 ms (31 to 36 ms where two fitted notes overlap) | 16 ms on every note |
| Overtones at the strike | 2nd at -14 to -16 dB, real (10 dB above the drum-only bar); 3rd to 8th at -20 to -30 dB, clear on C5 to F5, not above the drum-only bar on C6 | 2nd -19, 4.02 at -23, 7.03 at -21, 10.1 at -27 dB | 2nd -18, 4th -20 dB in the strike only |
| Overtones 0.3 s later | 2nd at -22 to -30 dB, the rest -30 dB or lower | 4.02 at -41, 7.03 at -45 to -56 dB | 2nd -32 dB |
| Fade of a long note | 12.5 to 18 dB a second | 20 dB a second | 17 to 19.5 dB a second |
| Short notes | ring on over the next notes: 15 dB down after 4 to 8 sixteenths | ring on: 15 dB down after 5 to 6 sixteenths | cut when the next note starts: 50 dB down after 2 sixteenths |

Conclusions:

- **The pulse is two detuned voices, not a tremolo.** A high-resolution spectrum of each long note shows two peaks about 9 cents apart (C6: 1043.0 and 1048.4 Hz in bars 13 and 17). The beat rate follows the pitch, as in t1's pan flute. v3's tremolo has the right rate and half the depth, and misses the wobble and the stereo movement. v2 has no pulse.
- **v3 chokes the melody.** Its half-beat notes are damped at the next note. In the original they ring through one to two beats, and D5 (bars 15 and 19) and G5 (bar 13) ring over the following notes. v2's free ring at 20 dB a second is close to the original. This is where v3's mallet lost against v2.
- **v2's bell-like overtones are not confirmed.** Its 4.02 and 7.03 overtones are loud at the strike; on C6 the original is no louder there than the drum-only bar. The lower notes do have a bright strike (3rd to 8th overtone around -20 dB), which v3 lacks.

### The plucked string

v3's pattern (eight eighths a bar at -18 dB) was checked by the fundamental only: a 4.5 Hz wide filter on every note from F3 to B4, looking for a note that starts on the slot and stands above the drum-only bar. v3's note is among the original's three strongest such notes in 24 of 64 slots:

| Slot | v3 plays | Found in the original |
|---|---|---|
| beat 3, odd bars | C4 | 4 of 4 |
| beat 4.5, odd bars | Ab3 | 4 of 4 |
| beat 2.5 | E4 | 5 of 8 |
| beat 1.5 | C4 | 5 of 8 |
| beat 3, even bars | C4 | 2 of 4 |
| beat 1 | Bb3 | 2 of 8 |
| beat 3.5, even bars | F4 | 1 of 4 |
| beat 4, odd bars | F3 | 1 of 4 (Ab3 seen in 3) |
| beat 2 | F4 | 0 of 8 (A3 seen in 3) |
| beat 3.5, odd bars | Bb3 | 0 of 4 |
| beat 4.5, even bars | Bb3 | 0 of 4 (Bb4 seen in 4) |
| beat 4, even bars | G5 | not tested, outside the range |

The test is strict and weak below 400 Hz, where the hand drums are loud, so a miss is a doubt, not a correction. It does say the pattern is confirmed for under half of its notes, and that beat 2 (F4) and beat 4.5 of the even bars (Bb3, perhaps an octave low) are the first to recheck.

## 3. Which of v3's changes helped

Handover scorer against the ogg-derived originals, mixes rebuilt from the parts (the rebuilt v2 and v3 match the delivered files to within 0.0001). **Higher is closer, 100% = original against its own repeat.** A section that plays the original itself scores about 135%.

v2, one part at a time (higher is closer, 100% = original against its own repeat):

| Mix | 1 to 4 | 5 to 12 | 13 to 20 | 21 to 24 | 25 to 28 | All |
|---|---|---|---|---|---|---|
| v2 drum layer alone | 135.0% | 53.0% | 34.1% | 135.2% | 108.4% | 79.8% |
| + lead | 135.0% | 91.0% | 34.1% | 135.2% | 108.4% | 90.3% |
| + mallet and bell = v2 | 135.0% | 92.0% | 77.1% | 133.7% | 109.4% | 102.4% |

v3, one part at a time (higher is closer, 100% = original against its own repeat):

| Mix | 1 to 4 | 5 to 12 | 13 to 20 | 21 to 24 | 25 to 28 | All |
|---|---|---|---|---|---|---|
| v3 drum layer alone, high-passed at 165 Hz | 108.6% | 36.2% | 2.3% | 4.4% | -0.9% | 29.0% |
| + synthesized deep drum | 122.5% | 50.3% | 16.4% | 18.4% | 13.3% | 43.0% |
| + lead | 122.5% | 91.6% | 16.6% | 18.4% | 13.3% | 54.5% |
| + mallet | 122.5% | 91.6% | 26.9% | 18.4% | 20.0% | 58.2% |
| + plucked string = v3 | 122.5% | 91.6% | 70.8% | 19.4% | 20.0% | 70.5% |

One v3 change at a time, on top of v2 (higher is closer, 100% = original against its own repeat):

| Mix | 1 to 4 | 5 to 12 | 13 to 20 | 21 to 24 | 25 to 28 | All |
|---|---|---|---|---|---|---|
| v2 | 135.0% | 92.0% | 77.1% | 133.7% | 109.4% | 102.4% |
| Drum layer: v3's, not high-passed | 124.1% | 92.2% | 65.4% | 21.7% | 24.4% | 70.3% |
| Deep drum: v2 layer high-passed, v3's deep drum | 133.3% | 91.1% | 76.7% | 131.8% | 108.6% | 101.3% |
| Lead: v3's | 135.0% | 92.2% | 77.2% | 133.7% | 109.4% | 102.4% |
| Mallet: v3's instead of v2's mallet and bell | 135.0% | 91.0% | 43.6% | 135.2% | 110.1% | 93.1% |
| Mallet and plucked string: v3's instead of v2's | 135.0% | 91.0% | 79.6% | 134.9% | 110.1% | 103.0% |
| Plucked string: v3's added to all of v2 | 135.0% | 92.0% | 84.6% | 133.6% | 109.4% | 104.4% |

One v2 part at a time, on top of v3 (higher is closer, 100% = original against its own repeat):

| Mix | 1 to 4 | 5 to 12 | 13 to 20 | 21 to 24 | 25 to 28 | All |
|---|---|---|---|---|---|---|
| v3 | 122.5% | 91.6% | 70.8% | 19.4% | 20.0% | 70.5% |
| v2 drum layer instead of v3's layer and deep drum | 135.0% | 92.3% | 79.7% | 134.9% | 110.1% | 103.4% |
| v2 mallet and bell instead of v3's mallet and plucked string | 122.5% | 91.6% | 65.1% | 21.3% | 24.1% | 69.7% |

Each change on its own:

| Change | Verdict | Why |
|---|---|---|
| Plucked string | **helped** | +7.5 points in bars 13 to 20 when added to v2 untouched. It is a real part that v2 only hinted at with low mallet notes. Only 24 of its 64 notes are confirmed so far. |
| Drum layer | **hurt most** | -11.7 points in bars 13 to 20 (v2's highs there are the original's own; v3's are a copied stroke), -10.9 in bars 1 to 4, and bars 21 to 28 fall from about 120% to about 23%. Part of the last figure is the wanted loss of the whoops. |
| Mallet | **mixed** | On the score, v3's mallet with its plucked string beats v2's mallet (79.6% against 77.1% over the same drums). Alone it scores far lower (43.6%), because v2's 289 notes also covered the plucked string. In pitch v3 is right where v2 has a wrong note and semitone clusters. In sound it lost: choked short notes, four slides missing, a tremolo in place of two voices. |
| Deep drum | **slightly worse, and audible where the user was content** | -0.4 to -1.9 points per section. It replaces a recorded drum the user calls fine with a sine that is 1.6 dB off per sixteenth in the opening. Its gain is the fills of bars 12, 20 and 28, which a loop of bars 1 to 4 cannot place. |
| Lead | **no difference** | +0.2 points. Same 16 notes and voice, 2 dB lower, plus the held C5. |

v3's parts over v2's drum layer score 79.7% in bars 13 to 20 and 103.4% overall, above both versions. That mix is in the listening folder for bars 13 to 20.

## Ear verdict

The user heard `experiment_bars13-20_v3_parts_over_v2_drum_layer` on 2026-12-24: **it still sounds worse than v2**, with the higher score (103.4% against 102.4% overall, 79.7% against 77.1% in bars 13 to 20).

What this changes:

- **The drum layer is not the whole story.** With the drum layer made equal, v3's mallet and plucked string still lose to v2's mallet and bell. The verdicts "helped" for the plucked string and "mixed" for the mallet in the table above are the score's, not the ear's.
- **The score is a weak guide for these two voices.** It rewarded v3 for filling 1.15 to 3 kHz with the plucked string and did not charge for how the voices sound. Do not rank mallet or plucked string variants by it; use it only to catch gross level or band errors.
- **Which voice loses, and why, is not yet known.** The ear judged both together. The measured faults that the score does not hear are the likeliest causes, in this order: the mallet's short notes cut off at the next note, the tremolo in place of two beating voices, the missing slides, and a plucked string of which only 24 of 64 notes are confirmed, played at one level on every eighth. v2's wrong C#5 and its semitone neighbours evidently cost less to the ear than these.
- The other two experiment files have no verdict yet.

## What to do next

To bring t0 to the level of t1 v3.5, best first:

Nothing here starts before the user asks for it: no t0 v4 work yet.

The first step of the earlier list, asking the ear about v3's parts over v2's drum layer, is answered: it sounds worse than v2. The order below follows from that.

1. **Split the two v3 voices by ear.** Two short files over v2's drum layer: v3's mallet alone with v2's low notes kept, and v2's mallet with v3's plucked string (the second exists: `experiment_bars13-20_v2_plus_v3_plucked_string`). This tells which voice loses before either is rebuilt.
2. **Rebuild the mallet voice from the table above and judge every step by ear**, on v3's 23 notes: every note rings at 15 to 18 dB a second and is not cut by the next one; two voices about 6 cents flat and 3 cents sharp at equal level, slightly apart in stereo, no tremolo; the four slides, and every note starting about 15 cents flat for 40 ms; attack 18 ms at the top and about 30 ms from C5 to G5; a brighter strike on the lower notes. One change per listening file, since the score cannot rank them.
3. **Confirm the plucked string note by note**, by its overtones instead of the fundamental, starting with beat 2 and beat 4.5 of the even bars, then measure its voice (attack, fade, level per note) the way the mallet was measured here. Until then it is the least proven part of v3.
4. **Keep v2's fitted notes as the reference to beat, not as the goal.** They carry one wrong note and semitone neighbours, but the ear prefers them to v3's voices today. Replace them only when a rebuilt voice wins by ear.
5. **Keep the recorded deep drum and the full drum layer of bars 1 to 4 as the base**, as v2 and t1 v3.5 do. Use the synthesized deep drum only for the fill strokes of bars 12, 20 and 28, or leave it for the later drum rebuild.
6. **Fix the highs of bars 13 to 20 without the whoops.** v3's copied stroke is 2.2 dB short from 3 to 6 kHz. Shape it against bars 13 to 20 themselves, band by band.
7. **Decide bars 21 to 28 with the user.** With the whoops gone, those eight bars are 4 to 8 dB short in the middle of the spectrum and no part fills them. Either a replacement part is written, or the section stays thin on purpose.

## Files

- Listening: `~/Desktop/stone-age-listen/t0-v2-vs-v3/` with its `index.md`. All of it holds game audio and stays local.
- Results: `t0/v2-vs-v3/` (`notecheck.json`, `slides.json`, `ring.json`, `voice.json`, `pluck.json`, `ladder.json`, `bands.json`).
- Scripts: `tools/t0_v2_vs_v3/`, see its `README.md`.
