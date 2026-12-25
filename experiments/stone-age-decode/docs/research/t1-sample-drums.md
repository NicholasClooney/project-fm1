# t1 drums from freely licensed samples

t1's drum layer can now be played from two free SoundFonts instead of slices of the recording: `tools/t1_sample_drums.py` with the kit in `drums/t1-samples/`. The layer holds no game audio. In the t1 v3.6 mix it scores 67% on the tone score, against 98% for the slice layer and 65% for the FM drum kit of the same day. The score is not proof: nobody has judged this kit by ear yet.

## Result

Tone score (`scripts/tone.py`) of the t1 v3.6 mix with only the drum layer swapped, 2026-12-24:

| Drum layer | Bars 1-4 | 5-8 | 9-12 | 13-20 | 21-28 | All |
|---|---|---|---|---|---|---|
| Slices of the original (v3.6 as delivered) | 117% | 104% | 85% | 78% | 113% | 98% |
| FM drums, main kit (other task, same day) | 80% | 61% | 57% | 73% | 55% | 65% |
| Sample kit, first note list (2026-12-24) | 78% | 62% | 59% | 72% | 61% | 67% |
| **Sample kit with the added hits (2026-12-25)** | 74% | 60% | 60% | 70% | 61% | 65% |

The added hits cost two points of tone score and were kept because the user heard hits missing ([ear verdicts](#ear-verdicts), [hit count](#hit-count-against-the-original)). Mix peak 0.94 (0.90 before), so the soft limiter of `t1_v36.py` did not act. Whole bars are within about 2 dB of the drum target in each of eight bands; the low band is 2 to 3 dB short in bars 13 and 21.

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
| latelow, latedrum, lateslap, latehat (second strokes) | the samples of low, adrum, ringa and hat2 | | as those | 92 ms late | none |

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
    scratch/venv/bin/python -I tools/t1_sample_drums.py notes <M90 notes.json> drums/t1-samples/kit.json <target.wav> drums/t1-samples/t1_drums_notes.json --extra drums/t1-samples/extra_strikes.json
    scratch/venv/bin/python -I tools/t1_sample_drums.py render drums/t1-samples/kit.json drums/t1-samples/t1_drums_notes.json scratch/out/layer.wav

`render` alone needs only the banks and the two JSON files. Tests: `scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_t1_sample*.py'`.

**Each run loads both banks and uses 1.4 to 2.2 GB. Never start more than two at once.** Thirteen `match` runs started together took about 39 GB and crashed the Mac on 2026-12-24. `match` for all sounds in one process takes about 2 minutes, `choose` for all sounds about 20.

## Ear verdicts

Everything the user said after listening, oldest first, in the form of `docs/research/ear-verdicts.md` on `main`. Times are UTC.

| Date | Heard | The user's words or verdict | What followed | Source |
|---|---|---|---|---|
| 2026-12-25, about 08:00 | review page, single hits per sound | one isolated hit is too hard to judge; each row needs 1 to 2 bars of the sound in its real rhythm | two-bar clips per row | main relay |
| 2026-12-25, about 08:19 | review page, row "low", bars 1-2: original filtered to 30-260 Hz, then our low voice alone | our sample version has fewer hits than the original | hit count below; clips now play the whole kit in the band; hits added to the note list | main relay |
| 2026-12-25, before 14:08 | the sample drums with the added hits (the relay does not say whether the review page or the mix) | "yeah nah... feeling a bit off." | not accepted; no further round | main relay |

## Hit count against the original

`tools/t1_sample_onsets.py` counts hits (peaks of the spectral flux) in six bands over the drum-only bars, in the original and in our layer on the original's scale, and lists what is missing or extra by bar and step. The count moves by about 3 hits per two bars with the threshold: it finds candidates, it does not prove a hit is heard.

What the first note list lacked, 2026-12-25:

- **Mostly the clip, not the layer.** The row "low" played our plain low hits alone (6 to 7 in bars 1-2) against a band that also holds the bending and the rising low drum and the bottom of the congas (about 20 hits). With every voice of the kit the band had 23 hits and no hit on a step was missing.
- **Second strokes about 92 ms after an 8th note**, which the pattern cannot hold: after steps 2 and 6 in every bar from 21 on, after steps 8, 12 and 14 in the even ones, and after step 14 in bars 2 and 4. Some are a low drum (the 88-260 Hz band rises by about 30 dB), some a mid drum, some a tick.
- **Steps without a note**, mostly hat strokes above 7 kHz from bar 21 on.
- **The thump under 60 Hz of every low drum hit.** Our tom has the 93 Hz fundamental at the right level and 12 to 27 dB less below 60 Hz.
- No hit was lost to the cut of the low drum by its next hit.

| Band | Original hits | Missing before | Missing now | Extra before | Extra now |
|---|---|---|---|---|---|
| 30-88 Hz | 61 | 49 | 35 | 0 | 1 |
| 30-260 Hz | 95 | 13 | 1 | 28 | 29 |
| 200-800 Hz | 188 | 19 | 8 | 6 | 12 |
| 330-3300 Hz | 140 | 14 | 8 | 16 | 16 |
| 1500-11000 Hz | 124 | 12 | 12 | 11 | 12 |
| 7000-11000 Hz | 208 | 40 | 32 | 2 | 2 |

The fix: `t1_sample_onsets.py candidates` turns the missing hits into `drums/t1-samples/extra_strikes.json` (427 strikes: a hit missing on the same step in half of the measured bars of one parity is offered in every bar of that loop), four voices play 92 ms late, and `notes --extra` offers the strikes to the level fit, which kept 340 of them. `tools/test_t1_sample_onsets.py` fails on the first note list and passes now for the three bands from 30 to 3300 Hz.

Still open, as expected failures in that test: the thump under 88 Hz (a kick under the low drum did not supply it), hat strokes above 1.5 kHz (the late tick is fitted too quiet to count), and the low band's extra hits (steps 2, 6 and 14 of bars 1 to 4, there since the first list).

    scratch/venv/bin/python -I tools/t1_sample_onsets.py <original.wav> drums/t1-samples/kit.json drums/t1-samples/t1_drums_notes.json <onsets.json>
    scratch/venv/bin/python -I tools/t1_sample_onsets.py candidates <onsets.json> drums/t1-samples/t1_drums_notes.json drums/t1-samples/extra_strikes.json

Run the first on a note list fitted without `--extra`, or the candidates describe what is left and not what the pattern lacks.

## Review by ear

`tools/t1_sample_review.py` builds a static page with one row per sound. A single hit proved too hard to judge, so each row plays two bars of the sound in its rhythm: the original filtered to the sound's band, our whole kit on the same bars through the same filter, the two as an A/B file (original, ours, original), and the same bars with the next two ranked candidates in the sound's place where it has a template. The row's voice alone and the single hits sit under a fold. Each row takes a verdict (good, close, wrong), a note and an optional "use this one instead"; they are kept in the browser, and "Copy all" exports them as plain text.

The bars are the two in a row with the most strikes of the sound, taken from the drum-only bars when it plays there. **Compare like with like:** a band holds several drums, so a clip of one voice alone has fewer hits than the filtered original and reads as missing notes. Original and ours share one scale, so a level difference is real.

    scratch/venv/bin/python -I tools/t1_sample_review.py <original.wav> <classes.json> drums/t1-samples/kit.json drums/t1-samples/t1_drums_notes.json <templates folder> <matches.json> <out folder>
    python3 -I tools/t1_sample_review.py serve <out folder> 8795

The out folder holds game audio: keep it outside the repository. `serve` listens on all interfaces and answers byte-range requests, which phones need to play audio. The candidates are ranked by template distance alone, so one of them can score closer than the chosen sample and still have lost inside the whole layer.

## Not done

- Not accepted by ear: after the added hits the user still found it "a bit off" ([ear verdicts](#ear-verdicts)), and the work stopped there. The listening files (original then ours, per sound and for the mix) are outside the repository because they hold game audio.
- The hat and the shaker are fitted up to 12 dB above their catalogued hits on some steps; these may be a second, louder cymbal sound that the pattern does not tell apart.
- lowglide, swoop, tone240 and the roll have no template. Their pitch and decay settings come from measurements of single hits of the original.
- The pattern and the levels of bars 5 to 20 are fitted to the slice layer, which also holds the pitched parts under the drums.
