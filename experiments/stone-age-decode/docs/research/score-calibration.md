# Score calibration against the ear

Every measure we have, tested on the pairs of versions the user's ear has ranked ([ear-verdicts.md](ear-verdicts.md)). Done 2026-12-25 for mission M98, after the process review's proposals 5 and 6. No listening file came out of it.

**Summary**

- Six pairs could be measured. 22 measures were run over them, on all bars the user heard and again without the bars that play the recording.
- `tone.py` ranks one pair against the ear and cannot tell another apart. 17 other measures fail the same way, among them long-term spectrum, attack, beat level, band level per bar and note count.
- One measure agrees on every pair: **hit timing per band**. Three more never contradict the ear but are within the noise on one or two pairs: modulation, stereo placement and the semitone spectrum.
- The combined score is the mean of those four. It puts all six pairs in the ear's order, the closest one by 1.2 points.
- **This is a filter, not proof.** Five ordered pairs cannot validate anything; they can only throw measures out. Never report the combined score as evidence that a version sounds right. Add every new verdict as a pair and run the test again.

## The scorer

From `experiments/stone-age-decode`, with the local audio set in `scratch/calibration-set` (see [The audio](#the-audio)):

    scratch/venv/bin/python -I tools/ear_score.py score --track t1 --original-audio-bars 1-4,21-28 <render.wav>
    scratch/venv/bin/python -I tools/ear_score.py pairs

- **Direction: higher is closer.** 100% = the original against its own repeated bars, 0% = the original against other shortlist tracks. The tool prints this line first, every time.
- `--original-audio-bars` is required: the bars where the render plays the recording itself (`none` when there are none). They are left out of every total. As a guard, a bar that is closer to the recording than the recording's own repeat (log-mel distance under half the own-repeat distance) is left out too, and reported.
- Sections that are left out print "plays the recording (by construction), not scored". The total is the `REBUILT` row.
- The render's level is matched to the original over the scored bars, so a level offset of the whole file does not count.
- `--offset-bar 13` scores a clip that starts on bar 13. `--all-measures` prints all 22.
- `pairs` reruns the test below from `calibration/pairs.json` and warns when the measures that pass no longer match the combined score.
- One run takes about 3 seconds for `score` and 12 for `pairs`, at about 1.2 GB peak memory.

## The pairs

"Heard" is what was played to the user. Sources are the ledger rows of the given date.

| Pair | The ear liked less | The ear preferred | Bars | Verdict |
|---|---|---|---|---|
| t1-bass-run | v3.4 (reconstructed) | v3.5 | 13 to 20 | 12-23: v3.4 "muddy and also a little bit noisy", v3.5 "Sounds right now" |
| t1-synth-r1 | v3.6 with synthesized drums, round 1 | v3.5 with the syx bass | all | 12-23: "pretty bad" against "sounds exactly like og" |
| t1-synth-r14 | v3.6 with synthesized drums, round 14 | v3.5 with the syx bass | all | 12-24: "感觉 t3.6+ 也不怎么行" |
| t1-syx-bass (same) | v3.5, cached bass | v3.5 with the syx bass | all | 12-23: both right; a measure must score them alike |
| t0-v3-vs-v2 | v3 | v2 | all | 12-24: v2 sounds much better than v3 as a whole |
| t0-v3-parts | v3's parts over v2's drum layer | v2 | 13 to 20 | 12-24: "v3 的乐器配上 v2 的鼓层 还是没有 v2 好" |

Weak points of the set:

- **t1 v3.4 is a reconstruction.** Its audio was not handed over. It was rendered again from `t1_notes12.mid`, `v34.json` and a rebuilt FM1 bass line. Checks: `tone.py` gives the logged 99 / 104 / 85 / 79%, the bass energy above 900 Hz is -34.6 dB (the log says -35 dB), and the bar-start notes match v3.5's to 63 dB. It is still not the file the user heard.
- The two synthesized drum mixes sit on v3.6's instruments, which the user has not judged alone. The pairs assume the drums are what made them bad.
- The ear's verdict on the bass run is about a few notes around 0:30. The pair is scored over bars 13 to 20.
- The t0-v3-parts files are the m4a clips the user heard, decoded again.

Pairs that cannot be measured, because the audio is gone. Only the logged `tone.py` figures exist:

| Pair by ear | Logged tone score | Tone score ranks it |
|---|---|---|
| t1 v1 < v2 | 48% < 89% | like the ear |
| t1 v2 < v3 | 89% < 98% | like the ear |
| t1 v3 < v3.1 (pan flute "much better") | 98% = 98% | cannot tell |
| t1 v3.2 < v3.3 (tone at 9 seconds fixed) | 98% < 99% | within its rounding |
| t0 v1 ("terrible") < v2 | about 80% < 102% | like the ear, but 80% for "terrible" |

A re-render of t1 v2 with the handed-over `render2.py` scores 95%, not the logged 89%: the script changed after v2, so v1 to v3.3 cannot be rebuilt as heard and were left out.

## What each measure says

Each cell is the closeness of the preferred version minus that of the other, in points. Positive is the ear's order. "tied" in the result means a gap of one point or less. For the "same" pair every measure gives 0.0, so it is not shown.

Scope "rebuilt": only bars neither version takes from the recording. For t1 that is bars 5 to 20, for t0 v2 against v3 also 5 to 20.

| Measure | What it compares | bass run | synth r1 | synth r14 | t0 v3 vs v2 | t0 v3 parts | Result |
|---|---|---|---|---|---|---|---|
| `tone` | `tone.py`: log-mel, 80 bands, 10 ms | -0.8 | +20.3 | +15.1 | +2.8 | **-3.1** | drop |
| `ltspec` | long-term spectrum per bar | **-1.2** | +26.0 | +10.3 | -0.1 | **-5.1** | drop |
| `mrstft` | log-mel at 1.5, 10 and 23 ms | -0.7 | +19.1 | +14.1 | +2.1 | **-3.7** | drop |
| `excess` | only what the render has too much of | -1.0 | +3.1 | +0.7 | **-19.4** | +4.1 | drop |
| `deficit` | only what the render lacks | -0.2 | +110.2 | +90.4 | +10.6 | **-5.6** | drop |
| `onset` | onset strength every 2.9 ms, correlation | -0.3 | +31.2 | +29.4 | +8.5 | +10.0 | drop: bass run tied, wrong side |
| `hits` | **hit times per band, missing and extra hits** | +2.9 | +21.2 | +12.3 | +3.8 | +1.1 | **keep** |
| `attack` | log-mel in the 40 ms after each onset | -0.5 | +23.1 | +20.5 | +1.3 | **-4.0** | drop |
| `envcorr` | `cmp.py`: band envelope correlation | +2.6 | +11.7 | +6.2 | -0.4 | **-1.4** | drop |
| `mod` | 1 to 20 Hz modulation of each band's level | +0.6 | +20.5 | +13.8 | +0.0 | +0.3 | weak |
| `bandbar` | level per band and bar | **-2.3** | +13.1 | -0.3 | +3.1 | +2.9 | drop |
| `bandbar_max` | the same, worst band | -0.4 | +13.8 | +0.2 | **-2.4** | **-5.6** | drop |
| `beat` | level per band and beat | -0.6 | +16.2 | +4.1 | +1.4 | +0.1 | drop: bass run tied, wrong side |
| `step16` | level per band and sixteenth | -0.5 | +19.6 | +9.4 | +1.0 | +1.0 | drop: bass run tied, wrong side |
| `gaps` | level between hits (10th percentile) | **-1.3** | +10.7 | +4.1 | +3.8 | +5.3 | drop |
| `peaks` | level on hits (95th percentile) | -1.0 | +24.6 | **-2.4** | +1.7 | -0.0 | drop |
| `dynamics` | depth of each band's level | **-1.3** | +12.1 | +4.6 | +4.7 | +2.0 | drop |
| `stereo` | left minus right per band and beat | +0.6 | +20.7 | +13.3 | +10.3 | +14.8 | weak |
| `chroma` | `cmp.py` note match | +0.8 | +7.1 | +1.4 | +13.7 | -0.9 | drop: v3 parts tied, wrong side |
| `cqt` | semitone spectrum, cosine | +0.8 | +17.6 | +10.9 | +13.7 | +0.7 | weak |
| `notes` | note starts per semitone, F-score | +6.3 | +23.8 | +15.2 | +7.4 | **-7.2** | drop |
| `notecount` | number of note starts against the original's | +3.7 | -0.8 | +0.8 | +39.3 | **-6.0** | drop |
| **combined** | mean of `hits`, `mod`, `stereo`, `cqt` | +1.2 | +20.0 | +12.6 | +7.0 | +4.2 | agrees on all |

On the heard bars the picture is the same with larger gaps wherever one version plays the recording (`tone`: t0 v3 against v2 +29.9 instead of +2.8). The same four measures pass and the combined score agrees on all (+1.2, +37.0, +26.9, +27.0, +4.2). Run `pairs` for the full table.

The rule used: **drop** a measure that ranks any pair against the ear by more than a point, or whose order is wrong inside the noise. **Keep** one that agrees on every pair. **Weak**: the ear's order on every pair, but one point or less on some. The combined score takes keep and weak.

Reading it:

- **`tone.py` fails where the review said it would.** It prefers v3's parts over v2's drum layer (the logged 103.4% against 102.4%, here -3.1), because v3's plucked string fills a band. It cannot hear the bass run. On t0 v3 against v2 its gap falls from 29.9 to 2.8 points once the bars that play the recording are left out.
- **The same band-filling fools every level measure**: long-term spectrum, attack, band level per bar, deficit.
- **Note count against the melody ranks v3's parts above v2's**, by the audio measure here and by the note lists (v3 has the 23 melody notes, v2 has 289 fitted ones). The ear says the opposite. A right note list does not make a part sound right.
- **Hit timing** is the only measure that hears the two late bass notes of v3.4 and still ranks the others. It was written once and not tuned on the pairs (6 dB rise in 9 ms, hits within 25 dB of the band's loudest, 80 ms for a missing or extra hit).
- The original `tone.py` on the whole file, for the record (it normalises the whole file, the table above matches level per scope): v3.4 99%, v3.5 98%, v3.5 with the syx bass 98%, synth drums round 1 56%, round 14 65%; t0 v2 102%, v3 71%.

## How far to trust it

- 22 measures on five ordered pairs: one passing by luck is likely. `hits` passing is weak evidence, and its gaps on the two subtle pairs are 2.9 and 1.1 points.
- All four surviving measures are close to blind on the bass run (0.6 to 2.9 points) against 12 points and more on the drum pairs. The score will catch a bad drum layer. It will not catch one muddy part.
- The scale differs per measure and track. Compare versions of one track, never tracks with each other.
- Nothing here measures a part alone. The review's check sheet per part (proposal 5) is still needed for slides, ring, beating and wrong notes; `hits` is the first row of it that has been tested against the ear.
- Use: run `score` on a new render and its base. A drop of more than a point or two in `REBUILT` is a reason to look before the user listens. A rise is not a reason to skip the ear.

## The audio

`scratch/calibration-set/` is local and never committed: every file holds game audio. `calibration/pairs.json` names the files. Where they came from:

| File | Source |
|---|---|
| `t1_original.wav`, `t0_original.wav`, `other_b0.wav`, `other_d1.wav`, `other_f1.wav` | `~/Desktop/stone-age-shortlist/wav/sabgm_*.wav` |
| `t1_v3.5.wav` | restored working folder, `render3.py` as in the handover guide (identical to the Desktop copy) |
| `t1_v3.4_reconstructed.wav` | `render3.py` with `t1_notes12.mid`, `v34.json` and a bass line rebuilt like `fmbass_render.py ... small` from `fm_bass2_4.json`, levelled so its bar-start notes equal v3.5's |
| `t1_v3.5_syx_bass.wav` | `~/Desktop/stone-age-listen/t1-v3.5-syxbass/` |
| `t1_v3.6_synth_drums_r1.wav`, `..._r14.wav` | `~/Desktop/stone-age-listen/t1-v3.6-synthdrums/` |
| `t1_v3.6_slice_drums.wav` | `~/Desktop/stone-age-listen/t1-v3.6/` (not heard, in no pair) |
| `t0_v2.wav` | restored working folder, `t0try.py out/t0/t0_v2` |
| `t0_v3.wav` | `~/Desktop/stone-age-listen/t0-v3/` |
| `t0_bars13-20_*_clip.wav` | the m4a files in `~/Desktop/stone-age-listen/t0-v2-vs-v3/`, decoded with ffmpeg |

To add a pair: copy the heard file into the set, add it under `versions` with the bars that play the recording, add the pair with the ledger's words, run `pairs`, and update this doc and `COMBINED` in `tools/ear_score.py` if the result changes.
