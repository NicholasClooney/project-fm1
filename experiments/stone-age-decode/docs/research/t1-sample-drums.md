# t1 drums from freely licensed samples

t1's drum layer can now be played from two free SoundFonts instead of slices of the recording: `tools/t1_sample_drums.py` with the kit in `drums/t1-samples/`. The layer holds no game audio. In the t1 v3.6 mix it scores 67% on the tone score, against 98% for the slice layer and 65% for the FM drum kit of the same day. The score is not proof: nobody has judged this kit by ear yet.

## Result

Tone score (`scripts/tone.py`) of the t1 v3.6 mix with only the drum layer swapped, 2026-12-24:

| Drum layer | Bars 1-4 | 5-8 | 9-12 | 13-20 | 21-28 | All |
|---|---|---|---|---|---|---|
| Slices of the original (v3.6 as delivered) | 117% | 104% | 85% | 78% | 113% | 98% |
| FM drums, main kit (other task, same day) | 80% | 61% | 57% | 73% | 55% | 65% |
| **Sample kit (this work)** | 78% | 62% | 59% | 72% | 61% | 67% |

Mix peak 0.90, so the soft limiter of `t1_v36.py` did not act. Whole bars are within about 2 dB of the drum target in each of eight bands; the low band is 2 to 3 dB short in bars 13 and 21.

## The kit

One sample per drum sound, pitch shifted, some with an extra decay or a low-pass. "Template" is the distance to the averaged hit of the original (`check`, lower is closer; 5 to 6 dB is as close as any sample gets). Templates of sounds that never play alone (kick, cdrum, clave, shaker, hat2) also hold the sounds under them.

| Sound | Sample | Bank | Shift (semitones) | Shaping | Template |
|---|---|---|---|---|---|
| low (low hand drum) | Standard Tom 3 | GeneralUser GS | -5.3 | low-pass 160 Hz, cut by its next hit | 6.3 dB |
| lowglide (low drum that bends up) | Standard Tom 3 | GeneralUser GS | -5.3 | same, bends +8.7 over 200 ms from 250 ms on | none |
| swoop (short rising drum) | Standard Tom 3 | GeneralUser GS | +3.2 | rises 5.15 in 100 ms, decay 70 ms, low-pass 160 Hz | none |
| conga | Standard Tom 2 | GeneralUser GS | +11.8 | | 9.5 dB |
| slap | 55_28_TNR4_SHELL (marching tenor shell) | MuseScore General | -7.4 | decay 60 ms | 9.9 dB |
| tomd (mid drum, 293 Hz) | MTnr-3 mute 1 (marching tenor) | MuseScore General | -4.4 | | 11.1 dB |
| ringa, ruff2, ruff3 (ringing drum and its roll) | Closed Slap | MuseScore General | -2.8 | roll strokes 42 and 80 ms late | 9.6 dB |
| ringb | MTnr-sp2 hit 3 (marching tenor) | MuseScore General | -5.4 | decay 60 ms | 9.1 dB |
| hat | 58_74_HALFCRASH1 (marching cymbal) | MuseScore General | +0.3 | decay 20 ms | 5.9 dB |
| tone240 (240 Hz tone) | Standard Tom 1 | GeneralUser GS | +6.6 | low-pass 500 Hz, one fixed level | none |
| kick | Power Bass Drum 2 | MuseScore General | +0.8 | | 11.3 dB |
| cdrum (262 Hz drum) | Conga High Open | GeneralUser GS | -0.6 | | 12.3 dB |
| adrum | Electric Tom | GeneralUser GS | +3.1 | | 9.8 dB |
| clave | Low Woodblock | MuseScore General | -0.1 | | 21.1 dB |
| hat2 | Tambourine | MuseScore General | +5.0 | | 11.8 dB |
| shaker | China Crash | MuseScore General | +0.9 | decay 60 ms | 5.5 dB |

Choices that went against a ranking:

- **clave:** the template is mostly the hat above it, so its distance means little. Low Woodblock at its natural pitch has partials at 556, 1110 and 1219 Hz; the original's are 556, 1098 and 1215 Hz. A timbale rim ranked 0.05 dB better inside the layer with partials at 355, 515 and 663 Hz, and was not taken.
- **low:** the closest template match was a TR-808 tom, which fades 8 dB within 300 ms. The original holds its level until it is cut. A studio tom with a 160 Hz low-pass follows the original within 2 dB over the whole hit.
- **hat, shaker:** both are cymbal crashes cut short. Real hi-hat, cabasa and shaker samples ranked far lower (real cabasa 8.6 dB).

## How it was built

1. **Candidates** (`match`): every drum kit sample of both banks (310) against 13 averaged hits of the original, over pitch shift, extra decay and a few ms of lag. The 16 closest per sound are kept.
2. **Choice** (`choose`): each candidate is put into the whole layer, every note is given a level (step 4), and the layer is compared with the drum target on the drum-only bars (1-4 and 21-28) as 80 mel bands in 10 ms frames. The candidate with the smallest mean dB difference stays. Two passes over all sounds took the layer from 7.64 to 6.12 dB.
3. **Gain** (`level`): each voice's first catalogued hit gets the energy of the original hit inside the sound's band.
4. **Notes** (`notes`): the strikes come from the detected pattern of the FM drum task (1527 strikes, 18 voices). Levels are fitted for this kit: step by step, each note takes the level that brings 14 band energies in three time slices closest to the target in dB, louder bands counting more. A note takes the median level of its step across the bars of its section, and is dropped when it sounds in fewer than half of them. Then the notes of a step are turned down until the layer peaks no higher there than 1.2 times the original. 1372 notes remain.
5. **Mix:** the t1 v3.6 render (`tools/t1_v36.py render <layer.wav> <out.wav>` of the v3.6 task) with this layer in place of the slice layer, no other change.

What did not work: a non-negative energy fit of the note levels dropped notes and left the low drum 14 dB short; one gain per sound fitted on whole bars clipped the mix; the per-note levels of the FM task do not transfer to another kit.

## Sources and licenses

| Bank | File and SHA-256 | License | From |
|---|---|---|---|
| MuseScore General | `MuseScore_General.sf3`, `5b85b6c2…0b6fa3` | MIT. FluidR3 by Frank Wen, mono by Michael Cowgill, adapted by S. Christian Collins, temple blocks by Ethan Winer, drumline cymbals by Michael Schorsch | https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/ |
| GeneralUser GS 2.0.3 | `GeneralUser-GS.sf2`, `9575028c…688cfe` | GeneralUser GS License v2.0 by S. Christian Collins: free for any use, also commercial | https://github.com/mrbumpy409/GeneralUser-GS |

`tools/t1_sample_fetch.py` downloads both with their license texts into `scratch/t1-sample-banks/` and checks the hashes. The banks stay out of Git. The full hashes are in the kit file.

## Run it

From `experiments/stone-age-decode`, with the FM drum task's inputs at hand (its note list, drum target, 44.1 kHz original and hit catalogue; none of them is in Git):

    scratch/venv/bin/python -I tools/t1_sample_fetch.py
    scratch/venv/bin/python -I tools/t1_sample_drums.py level <original.wav> <classes.json> drums/t1-samples/kit.json
    scratch/venv/bin/python -I tools/t1_sample_drums.py notes <M90 notes.json> drums/t1-samples/kit.json <target.wav> drums/t1-samples/t1_drums_notes.json
    scratch/venv/bin/python -I tools/t1_sample_drums.py render drums/t1-samples/kit.json drums/t1-samples/t1_drums_notes.json scratch/out/layer.wav

`render` alone needs only the banks and the two JSON files. Tests: `scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_t1_sample*.py'`.

**Each run loads both banks and uses 1.4 to 2.2 GB. Never start more than two at once.** Thirteen `match` runs started together took about 39 GB and crashed the Mac on 2026-12-24. `match` for all sounds in one process takes about 2 minutes, `choose` for all sounds about 20.

## Review by ear

`tools/t1_sample_review.py` builds a static page with one row per sound. A single hit proved too hard to judge (user, 2026-12-25), so each row plays two bars of the sound in its rhythm: the original filtered to the sound's band, our sample alone on the same notes and levels, the two as an A/B file (original, ours, original), and the same bars with the next two ranked candidates where the sound has a template. Single hits sit under a fold. Each row takes a verdict (good, close, wrong), a note and an optional "use this one instead"; they are kept in the browser, and "Copy all" exports them as plain text.

The bars are the two in a row with the most strikes of the sound, taken from the drum-only bars when it plays there. The original clip still holds the other drums that share the band, so ours sounds sparser; both share one scale, so a level difference is real.

    scratch/venv/bin/python -I tools/t1_sample_review.py <original.wav> <classes.json> drums/t1-samples/kit.json drums/t1-samples/t1_drums_notes.json <templates folder> <matches.json> <out folder>
    python3 -I tools/t1_sample_review.py serve <out folder> 8795

The out folder holds game audio: keep it outside the repository. `serve` listens on all interfaces and answers byte-range requests, which phones need to play audio. The candidates are ranked by template distance alone, so one of them can score closer than the chosen sample and still have lost inside the whole layer.

## Not done

- No one has listened to it. The listening files (original then ours, per sound and for the mix) are outside the repository because they hold game audio.
- The hat and the shaker are fitted up to 12 dB above their catalogued hits on some steps; these may be a second, louder cymbal sound that the pattern does not tell apart.
- lowglide, swoop, tone240 and the roll have no template. Their pitch and decay settings come from measurements of single hits of the original.
- The pattern and the levels of bars 5 to 20 are fitted to the slice layer, which also holds the pitched parts under the drums.
