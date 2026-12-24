# t1 drums rebuilt as FM1 voices and notes

t1's drum and percussion layer, until now slices of the original recording, rebuilt from nothing: 16 drum sounds, each an FM1 (DX7) voice on the simulator, a pattern detected from the original's onsets, and a drum MIDI file. **In progress and not accepted: the user heard the first full render on 2026-12-23 and found it pretty bad.** Work went back to single hits, compared one by one with the original. The tone score of the latest internal render is 58% against 98% for the slice layer. Started 2026-12-23.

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
- Not catalogued yet: two hits in bar 2 (steps 10 and 11: a swelling 657/759 Hz sound and a bright one from 2.4 to 6.6 kHz). They leave bars 2, 4 and their copies 4 to 10 dB short between 450 Hz and 3.6 kHz.

## Method

1. **Voice search** (`tools/t1_drums_fit_voice.py`): one DX7 voice per sound, found by changing one parameter at a time on the simulator and keeping what lowers the distance to the catalogued hits (`drums/t1/classes.json`). The distance is blind to level and has three parts: mean dB difference of mel bands at two time resolutions inside the sound's band; a fine-band magnitude difference that the loudest partials dominate; and a charge for energy outside the band.
2. **Pattern from onsets** (`tools/t1_drums_onsets.py`): for every step, what the step adds to the spectrum (45 ms after minus 30 ms before) is explained as a sum of the same "added" spectra of the catalogued hits. A sound strikes where its share is within 14 dB of its catalogued hit. The references are the original's hits, not our voices, so a poor voice cannot move the pattern. Result: `drums/t1/pattern.json`.
3. **Loudness** (`tools/t1_drums_transcribe.py`, then `tools/t1_drums_trim.py`): on the allowed steps only, one loudness per note, fitted on mel band energies; then one mixer level per voice, at most 6 dB. Velocity changes loudness only (velocity sensitivity 4 on carriers, none on modulators). Result: `drums/t1/t1_drums.mid` (one track per voice, the key held as long as the note), `drums/t1/t1_drums_notes.json`, levels and pans in `drums/t1/kit.json`.
4. **Render** (`tools/t1_drums_render.py`): the MIDI file on the kit gives the drum layer. For bars 5 to 20 the target is the slice layer, for the drum-only bars the original.
5. **Single hits for the ear** (`tools/t1_drums_hits.py`): the original hit, then our voice at the same loudness, per sound.

What went wrong on the way, and the fix:

- The first search compared only inside the sound's band. Voices then carried most of their energy elsewhere (the hat below 30 Hz, the shaker above 11 kHz), and the loudness fit pushed them down. Fixed by the charge for out-of-band energy.
- The first search matched the average spectrum and missed the strongest pitches (slap at 1910 instead of 822 Hz). Fixed by the fine-band term.
- Loudness fitted on magnitudes came out 2 to 9 dB low in every band. Fitted on energies now.
- A hand-written pattern, and a detector that watched narrow bands around each sound's partials, both failed: every strike raises every band a little.

## FM or code synth

All 16 are FM1 voices; no code synth was needed so far. Weakest as FM: the metal tick (many fixed lines, the voice gives clusters and misses the 4.0 kHz line), the clave (extra partials between 620 and 755 Hz) and the shaker (noise from feedback only). If the ear rejects those, a small noise-and-filter synth is the fallback.

## Numbers (2026-12-24, internal round 3)

Synthesized layer minus target, dB per band, one bar of each kind:

| Bar | 30-110 | 110-220 | 220-450 | 450-900 | 900-1800 | 1800-3600 | 3600-7000 | 7000-10800 Hz |
|---|---|---|---|---|---|---|---|---|
| 1 | -0.4 | -0.3 | -0.4 | -1.9 | -2.7 | -3.9 | -3.9 | -4.9 |
| 2 | -0.3 | -0.6 | -2.0 | -10.1 | -8.0 | -6.0 | -4.7 | -5.1 |
| 5 | -0.7 | -0.6 | -1.5 | -1.4 | -0.3 | -3.5 | -2.6 | -5.3 |
| 13 | -1.0 | -0.8 | -1.3 | -1.4 | -1.3 | -4.2 | -1.9 | -1.9 |
| 21 | -0.9 | -1.0 | -1.4 | -1.9 | -1.3 | -4.3 | -1.8 | -1.0 |
| 25 | -0.7 | -0.4 | -1.4 | -1.4 | -1.4 | -4.6 | -3.0 | -1.7 |

Tone score (`tone.py`, scored against the ogg-derived WAVs the handover used) of t1 v3.6 with each drum layer:

| Drum layer | 1-4 | 5-8 | 9-12 | 13-20 | 21-28 | all | long-term spectrum |
|---|---|---|---|---|---|---|---|
| slices of the original | 117% | 104% | 85% | 78% | 113% | 98% | 0.4 dB |
| round 1 (heard by the user: pretty bad) | 55% | 51% | 53% | 67% | 48% | 56% | 2.1 dB |
| round 3 (not heard) | 68% | 52% | 49% | 70% | 49% | 58% | 1.9 dB |

The slice layer scores high because it is the original. A mix with the synthesized layer holds no original audio at all.

## Run it

From `experiments/stone-age-decode`, with a venv holding numpy, scipy, soundfile and mido, and a target WAV at 44.1 kHz (bars 1 to 4 and 21 to 28 from the lossless original, bars 5 to 20 from the slice layer; game audio, keep it under `scratch/`):

    scratch/venv/bin/python -I tools/t1_drums_fit_voice.py <target.wav> drums/t1/classes.json drums/t1/voices <sound>... [--background <render of the others>.wav]
    scratch/venv/bin/python -I tools/t1_drums_onsets.py <target.wav> drums/t1/classes.json drums/t1/pattern.json --skip low,lowglide,swoop
    scratch/venv/bin/python -I tools/t1_drums_transcribe.py <target.wav> drums/t1/kit.json drums/t1/t1_drums_notes.json drums/t1/t1_drums.mid --pattern drums/t1/pattern.json --write-kit
    scratch/venv/bin/python -I tools/t1_drums_trim.py <target.wav> drums/t1/t1_drums.mid drums/t1/kit.json --limit-db 6
    scratch/venv/bin/python -I tools/t1_drums_render.py drums/t1/t1_drums.mid drums/t1/kit.json scratch/t1_synth_drums.wav
    scratch/venv/bin/python -I tools/t1_drums_hits.py <target.wav> drums/t1/classes.json drums/t1/kit.json <folder outside the repository> --m4a
    scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_t1_drums*.py'

Set every `gain_db` in the kit to 0 before transcribing again. The full mix is t1 v3.6's own render with the synthesized layer in place of `drums4.wav` (see t1-v3.6.md on its branch). `t1_drums_hits.py` writes cuts of the game's recording: never into the repository.

## Open

- The user's ear on the single-hit pairs (`~/Desktop/stone-age-listen/t1-drum-hits/`, local) decides which voices are redone first. No full render is offered until the pairs are close.
- The two uncatalogued hits of bar 2; the hat, clave and shaker voices.
- The 1 kHz and up percussion of bars 5 to 12 is transcribed from the slice layer, which already holds it (the original's bars 7 and 8 above 1 kHz).
- Real FM1: each sound is its own voice, so the kit needs 16 voices at once. Whether the FM1 can hold more than one voice at a time is not known here; otherwise each voice needs its own pass. Nothing was sent to the hardware, and the SysEx safety limits were not read. Every note is also band-limited in the render (28 Hz to 10.6 kHz), which the hardware would not do.
- t0's drums are out of scope here.
