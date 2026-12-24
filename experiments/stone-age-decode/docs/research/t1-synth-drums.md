# t1 drums rebuilt as FM1 voices and notes

t1's drum and percussion layer, until now slices of the original recording, rebuilt from nothing: 16 drum sounds, a pattern detected from the original's onsets, and a drum MIDI file. Thirteen sounds are FM1 (DX7) voices on the simulator; both hats and the shaker fall back to a small noise synth, with an all-FM kit kept beside it. **Not accepted: the user heard the first full render on 2026-12-23 and found it pretty bad. Everything after that (rounds 3 to 14) was done by measure alone and is not yet heard.** Tone score of the latest render: 65% with the noise synth, 58% all FM, against 98% for the slice layer. A mix with the synthesized layer holds no original audio. Started 2026-12-23.

## Rules this work follows

- Nothing from the older Stone Age research was read or used, only this experiment and `lib/fm1-core`.
- Measured on the game's lossless t1 (22.05 kHz, 16 bit), resampled to 44.1 kHz in memory. **The music holds nothing above 11.025 kHz**, so no voice is fitted for brightness there and every rendered note is cut off above 10.6 kHz (60 dB down from 11.5 kHz). Hats and shaker are matched up to that edge only.
- A voice's tone is fixed from catalogued hits in the drum-only bars (1 to 4, 21 to 28). The transcription sets loudness only: which steps, how loud. An earlier trial that let every voice sound on every step put most voices on most steps to fake missing sounds.
- Tone score and the dB figures below are not proof. The user's ear decides.

## The sounds

Positions are bar and 16th step (1 to 16) on t1's grid: bar 105808 samples at 44.1 kHz, off-16ths at +0.30 beat. Pan is (L-R)/(L+R), + is left.

| Voice | What it is | Measured on the original | Catalogued hit | Pan |
|---|---|---|---|---|
| `low` | low hand drum, plain | 97 Hz, a thud near 30 Hz at the strike, rings at about -18 dB until the next low hit cuts it | bar 1 step 8 | -0.5 |
| `lowglide` | same drum, bent up slowly | 92 to 131 Hz over 0.45 s | bar 2 step 1 | -0.5 |
| `swoop` | same drum, fast swoop | 168 to 201 Hz, thud at 34 to 46 Hz | bar 1 step 5 | -0.5 |
| `conga` | open conga, F#4 | 365 Hz, weaker 291 and 526 Hz | bar 2 step 7 | +0.3 |
| `slap` | high slap | 822 Hz with 409, 1178, 1706, 1916, 2503 Hz, gone in 60 ms | bar 2 step 2 | -0.6 |
| `tomd` | tuned drum, D4 | 293, 443, 588, 884 Hz | bar 2 step 3 | -0.5 |
| `ringa` | ringing hand drum, high | 364, 571, 659, 754, 871 Hz | bar 1 step 10 | +0.4 |
| `ringb` | ringing hand drum, mid | 530, 699, 810, 906, 989 Hz | bar 2 step 8 | +0.3 |
| `hat` | metal tick | fixed lines from 3.4 to 9.7 kHz (3984, 4136, 5021, 5994, 6594 Hz and more), 30 dB down in 46 ms | bar 1 step 9 | +0.1 |
| `tone240` | held tone after step 2 | 242 Hz | bar 1 step 2 | +0.4 |
| `kick` | kick, from bar 13 | 66 Hz | bar 21 step 1 | 0 |
| `cdrum` | drum on C4, from bar 5 | 262 Hz with 456 and 629 Hz | bar 21 step 6 | -0.6 |
| `adrum` | drum on A3, from bar 5 | 225 Hz | bar 21 step 9 | +0.4 |
| `clave` | clave-like hit, from bar 5 | 556 Hz with 1098, 1215, 2649 Hz | bar 21 step 4 | 0 |
| `hat2` | second hat, from bar 5 | 7.9 to 8.6 kHz, decays slower | bar 21 step 3 | -0.3 |
| `shaker` | shaker, from bar 5 | broadband 1 to 11 kHz on the quarter notes, extra off-steps from bar 25 | bar 21 step 5 | 0 |

- The low drum's three voices behave as one drum head: a new hit cuts the old one. The note list holds each until the next.
- The last six never play alone. Their voices were fitted with a render of the first nine added to the candidate.
- Repeated bars of the original are not sample-identical (bar 1 against bar 3 differs by only -9 dB), so a hit cannot be isolated by subtracting bars.
- **The roll.** In every even bar the high ringing drum is rolled after step 10: three strokes at 0, about 42 and about 80 ms, rising (-43, -28, -17 dB in the 330 to 3300 Hz band). First taken for two unknown sounds, it left bars 2 and 4 up to 10 dB short between 450 Hz and 3.6 kHz. The second and third strokes are `ruff2` and `ruff3` in the kit: the `ringa` voice again, started 42 and 80 ms late (`delay` in `kit.json`, written into the note's tick). The "bright hit" one step later is the hat and the slap together.

## Method

1. **Voice search** (`tools/t1_drums_fit_voice.py`): one DX7 voice per sound, found by changing one parameter at a time on the simulator and keeping what lowers the distance to the catalogued hits (`drums/t1/classes.json`). The distance is blind to level and has four parts: mean dB difference of mel bands at two time resolutions inside the sound's band; a fine-band magnitude difference that the loudest partials dominate; a charge for energy outside the band; and a charge for a tail that rings on after the catalogued hit ends (above -25 dB at 80 ms or -45 dB at 250 ms after it, or growing again while the key is still down). Sounds marked `fixed` (hats, clave, shaker) start half of their restarts from fixed-frequency operators.
2. **Pattern from onsets** (`tools/t1_drums_onsets.py`): for every step, what the step adds to the spectrum (45 ms after minus 30 ms before) is explained as a sum of the same "added" spectra of the catalogued hits. A sound strikes where its share is within 14 dB of its catalogued hit (per sound: kick 8, held tone 10, high ringing drum 18). The references are the original's hits, not our voices, so a poor voice cannot move the pattern. The late roll strokes are looked for alone, in a 30 ms window at their own delay. Result: `drums/t1/pattern.json`.
3. **Loudness** (`tools/t1_drums_transcribe.py`, then `tools/t1_drums_trim.py`): the low drum head by a path search below 215 Hz (compared on compressed magnitudes, so ringing through a silence costs as much as a missed hit); every other voice on its allowed steps only, one loudness per note, fitted on the energies of 16 wide bands. Then one mixer level per voice, at most 6 dB, fitted on whole-bar energies in 24 bands. Velocity changes loudness only (velocity sensitivity 4 on carriers, none on modulators). Result: `drums/t1/t1_drums.mid` (one track per voice, the key held as long as the note), `drums/t1/t1_drums_notes.json`, levels and pans in `drums/t1/kit.json`.
4. **Render** (`tools/t1_drums_render.py`): the MIDI file on the kit gives the drum layer. For bars 5 to 20 the target is the slice layer, for the drum-only bars the original.
5. **Single hits for the ear** (`tools/t1_drums_hits.py`): the original hit, then our voice at the same loudness, per sound.
6. **Noise voices** (`tools/t1_drums_noise.py`): see [FM or code synth](#fm-or-code-synth).

What went wrong on the way, and the fix:

- The first search compared only inside the sound's band. Voices then carried most of their energy elsewhere (the hat below 30 Hz, the shaker above 11 kHz), and the loudness fit pushed them down. Fixed by the charge for out-of-band energy.
- The first search matched the average spectrum and missed the strongest pitches (slap at 1910 instead of 822 Hz). Fixed by the fine-band term.
- Loudness fitted on magnitudes came out 2 to 9 dB low in every band. Fitted on energies now.
- A hand-written pattern, and a detector that watched narrow bands around each sound's partials, both failed: every strike raises every band a little.
- Voices rang on long after the original's hit (the kick still at -15 dB after 0.8 s), which filled the gaps between hits. Fixed by the tail charge. A tighter version of it (no growth at all between the end of the hit and key-up) made the kick, both mid drums and the clave worse in the mix (62% against 65%), so those four keep the first tail rule; the other FM voices use the tighter one.
- The per-note loudness fit, done on 80 narrow bands, came out 3 to 7 dB low in the highs: a voice whose lines sit a little beside the original's got no credit. Fitted on 16 wide bands now.
- The mixer trim fitted per step inherits every difference in time shape. It compares whole bars now, and the bands land within about 1 dB (110 to 220 Hz: 2 to 3 dB low).
- The held 242 Hz tone had harmonics from 484 Hz at -20 dB that sounded in the quiet cells. Refitted with a heavy charge outside its band, on algorithm 32 (six plain carriers, no modulation).
- Taking the low drum's strikes from the onset detector (a note on each, only sound and hold searched) scored lower than the path search (60% against 62%) and was dropped.

## FM or code synth

Thirteen sounds are FM1 voices. **Both hats and the shaker use a small code synth in the main kit**, because FM on the simulator did not reach them:

- The original's hat and shaker rise over 10 to 25 ms, hold, then fall. A DX7 operator at full level attacks at once; the fitted FM voices answered by starting 14 to 20 ms early or by clicking.
- They are noise in fixed bands (the hat from 3.4 to 9.7 kHz, the second hat 7.9 to 8.6 kHz, the shaker 1 to 11 kHz). FM gives clusters of lines or feedback noise that spreads below the band, which the ear and the scorer both hear between the hits.

The code synth (`tools/t1_drums_noise.py`) is noise through bands about a quarter octave wide (350 Hz at least), each band following a level curve measured from the catalogued hits at fixed times, then a straight decay. The measured power has twice the power of the 20 ms before the hit taken off, and the hat is measured from 1.4 kHz only, since the other drums leak into the hat's hits below that. Voice files: `drums/t1/voices/{hat,hat2,shaker}.noise.json`. Nothing above 10.8 kHz.

`drums/t1/kit_fm.json` is the same kit with the three FM voices instead (`hat.json`, `hat2.json`, `shaker.json`), for the real FM1. It scores 58% against 65%.

Weakest of the FM voices by measure: the C4 drum (fit distance 11 dB), the slap, the two ringing drums and the tuned drum (6 to 7 dB), the clave (7 dB, extra partials between 620 and 755 Hz).

## Numbers (2026-12-24, round 14)

Synthesized layer minus target, dB per band, one bar of each kind (main kit):

| Bar | 30-110 | 110-220 | 220-450 | 450-900 | 900-1800 | 1800-3600 | 3600-7000 | 7000-10800 Hz |
|---|---|---|---|---|---|---|---|---|
| 1 | +0.7 | -2.4 | +1.0 | -1.6 | -0.9 | -0.0 | +0.2 | +0.8 |
| 2 | -0.5 | -3.2 | -0.8 | -0.6 | +0.6 | +0.1 | +0.1 | +1.2 |
| 5 | +1.0 | -0.1 | -0.0 | -0.4 | +0.8 | -0.2 | +0.3 | -1.0 |
| 13 | +0.2 | -2.1 | +0.1 | +0.4 | +0.3 | -0.6 | +0.1 | +0.8 |
| 21 | +0.5 | -1.9 | +0.6 | -0.1 | +0.0 | -0.8 | +0.1 | -0.1 |
| 25 | -0.5 | -2.3 | +0.7 | +0.1 | +0.7 | -0.5 | -0.2 | -0.3 |

Tone score (`tone.py`, scored against the ogg-derived WAVs the handover used) of t1 v3.6 with each drum layer:

| Drum layer | 1-4 | 5-8 | 9-12 | 13-20 | 21-28 | all | long-term spectrum |
|---|---|---|---|---|---|---|---|
| slices of the original | 117% | 104% | 85% | 78% | 113% | 98% | 0.4 dB |
| round 1 (heard by the user: pretty bad) | 55% | 51% | 53% | 67% | 48% | 56% | 2.1 dB |
| round 3: pattern from onsets, partials on pitch | 68% | 52% | 49% | 70% | 49% | 58% | 1.9 dB |
| round 4: the roll added | 72% | 54% | 51% | 70% | 51% | 60% | 1.8 dB |
| round 6: tail charge, wide-band loudness, whole-bar trim | 71% | 57% | 55% | 72% | 51% | 62% | 1.7 dB |
| round 7: noise synth for hats and shaker | 79% | 64% | 59% | 73% | 55% | 65% | 1.1 dB |
| round 14, main kit (not heard) | 80% | 61% | 57% | 73% | 55% | 65% | 1.1 dB |
| round 14, all-FM kit (not heard) | 66% | 50% | 47% | 70% | 52% | 58% | 1.4 dB |

- The slice layer scores high because it is the original. A mix with the synthesized layer holds no original audio at all.
- Rounds 7 to 14 moved between 60% and 65%: the score stopped improving, so the work stopped there.
- What the score still charges (it averages the dB difference of every 10 ms cell, quiet ones included): between the hits the synthesized layer is 2 to 7 dB louder than the original below 700 Hz, and on the hits it is 3 to 6 dB lower from 700 Hz to 4 kHz, although whole bars match. The voices are shorter and peakier on the strike and longer in the tail than the real drums.
- The synthesized layer peaks higher than the slices (0.5 to 0.85 against 0.45 to 0.7), so v3.6's soft limiter acts on the main-kit mix (peak 1.08 before it); it does not on the all-FM mix.

## Run it

From `experiments/stone-age-decode`, with a venv holding numpy, scipy, soundfile and mido, and a target WAV at 44.1 kHz (bars 1 to 4 and 21 to 28 from the lossless original, bars 5 to 20 from the slice layer; game audio, keep it under `scratch/`):

    scratch/venv/bin/python -I tools/t1_drums_fit_voice.py <target.wav> drums/t1/classes.json drums/t1/voices <sound>... [--background <render of the others>.wav]
    scratch/venv/bin/python -I tools/t1_drums_noise.py <target.wav> drums/t1/classes.json drums/t1/voices hat hat2 shaker
    scratch/venv/bin/python -I tools/t1_drums_onsets.py <target.wav> drums/t1/classes.json drums/t1/pattern.json --skip low,lowglide,swoop
    scratch/venv/bin/python -I tools/t1_drums_transcribe.py <target.wav> drums/t1/kit.json drums/t1/t1_drums_notes.json drums/t1/t1_drums.mid --pattern drums/t1/pattern.json --write-kit
    scratch/venv/bin/python -I tools/t1_drums_trim.py <target.wav> drums/t1/t1_drums.mid drums/t1/kit.json --limit-db 6
    scratch/venv/bin/python -I tools/t1_drums_render.py drums/t1/t1_drums.mid drums/t1/kit.json scratch/t1_synth_drums.wav
    scratch/venv/bin/python -I tools/t1_drums_hits.py <target.wav> drums/t1/classes.json drums/t1/kit.json <folder outside the repository> --m4a
    scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_t1_drums*.py'

Set every `gain_db` in the kit to 0 before transcribing again. For the all-FM layer, trim and render with `drums/t1/kit_fm.json` on the same MIDI file. The full mix is t1 v3.6's own render with the synthesized layer in place of `drums4.wav` (see t1-v3.6.md on its branch). `t1_drums_hits.py` writes cuts of the game's recording: never into the repository.

## Open

- The user's ear. Single-hit pairs with the final voices are in `~/Desktop/stone-age-listen/t1-drum-hits/` (local, earlier rounds in `round1/` and `round2/`), full mixes and layers in `~/Desktop/stone-age-listen/t1-v3.6-synthdrums/` (labelled r14).
- The C4 drum and the clave are the poorest FM voices; the low drum's holds in bars 21 to 28 are unsure (the kick sounds with it there).
- The 1 kHz and up percussion of bars 5 to 12 is transcribed from the slice layer, which already holds it (the original's bars 7 and 8 above 1 kHz).
- Real FM1: each sound is its own voice, so the all-FM kit needs 16 voices at once. Whether the FM1 can hold more than one voice at a time is not known here; otherwise each voice needs its own pass. Nothing was sent to the hardware, and the SysEx safety limits were not read. Every note is also band-limited in the render (28 Hz to 10.6 kHz), which the hardware would not do. The noise voices cannot play on the FM1 at all.
- t0's drums are out of scope here.
