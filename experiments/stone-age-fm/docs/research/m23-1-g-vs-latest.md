# M23-1 audit: why G beat the "latest" Marinas render

Part C of M23-1 (Phase 4 audit). Measured only; the listening result of blind test 1 is added at the end. Summary: the overnight run never improved on G for the Marinas clip itself; "latest" is a different thing (class presets fitted on other tracks, mixed by a different chain), and it differs from G by about 4 LU of loudness and 4.6 dB of crest factor as well as by timbre. The score agrees with the "G is better" verdict, but it weights the woodblock noise region about 15 times more than the bass, drum fundamentals and pluck, so it cannot be trusted to rank those.

Tools: `tools/m23_1/audit/` (stages `stage_ab` to `stage_g`, run each from experiments/stone-age-fm as `../../scratch/marinas-lab/venv/bin/python -m tools.m23_1.audit.stage_ab`, and so on; unit tests: `python -m unittest tools.m23_1.audit.test_metrics`). They import the lab code from branch `m23-marinas`, exported read-only to `../../scratch/m23-1-out/audit/lab/marinas_lab` (`git archive m23-marinas tools/marinas`, then rename the folder). The code loads it on demand without touching `sys.path` or the working directory; `M23_1_OUT` redirects outputs (the export and `ref/` inputs stay in the default place). Importing any module has no side effects. Outputs: `../../scratch/m23-1-out/audit/*.json`, renders and a labelled `INDEX.md` in `../../scratch/m23-1-out/audit/renders/` (git-ignored, not released for judging).

## What "latest" is

- `marinas-latest-20s` is not the best Marinas parameter set of the night. `tools/marinas/marinas_latest.py` plays each instrument with a class preset from the library: flute `lead-voice-c2`, bass `bass-sub-c1` plus 0.5 x `bass-synth-c2`, drum `drums-tonal-c2`, woodblock `drums-noisy-c0`, tone (pluck) `other-pluck-c0`. Each stem is RMS-balanced to G's stem, summed, scaled to the clip's RMS, then peak-normalised together with the original. I reproduced it (correlation 0.999 with the shipped file).
- The night's own `marinas` job (both archives, final-paused at round 29, `0614` at round 28) has train loss 0.27585 against G's 0.278 on the same objective. Every physical parameter is within 0.3 % of its range of G, every gain within 3 %. So "latest Marinas params" is G; the search found nothing better for the clip.
- The class presets were fitted on auto-transcribed Demucs stems of other tracks. Demucs stems of synth game music leak, so those fits chase bleed. Their held-out scores on `sabgm_t0` are nearly tied across clusters (bass-sub c0/c1/c2 multiscale_spec 0.769/0.786/0.799).

## Parameter diff, latest vs G

Mean absolute difference as a fraction of each parameter's range, by instrument and group (`stage_ab.json`):

| instrument | group | diff | note |
| --- | --- | --- | --- |
| tone | tails | 0.67 | |
| drum | tails | 0.55 | |
| tone | room | 0.39 | each preset has its own room; G shares one |
| bass | room | 0.39 | |
| drum | room / noise_bw | 0.30 / 0.26 | |
| bass | bass_harm / pitch_drop | 0.28 / 0.21 | |
| woodblock | tails / wood_res / room | 0.22 / 0.21 / 0.18 | |
| woodblock | noise_bw | 0.07 | |

Gains are the big one: 16 of the 22 gains of `drums-noisy-c0` and `drums-tonal-c2` sit on or near the lower bound 0.27 or the upper bound 2.35. Woodblock attack gains `wood_high`, `tap`, `shell`, `rustle` are all at 0.27 (G: 1.14, 1.01, 2.35, 2.35), so the woodblock latest has almost no attack layer and is mostly the noisy tail. Drum `palm_tail` is 1.8 (G 0.27), `ring_attack` 0.27 (G 0.85). Bound hits per preset: drums-tonal-c2 7, other-pluck-c0 4, bass 3 + 3, drums-noisy-c0 2.

## Loudness, dynamics, mix chain

The pair as heard (`marinas-G-20s` vs `marinas-latest-20s`, decoded):

| | original | G | latest |
| --- | --- | --- | --- |
| integrated loudness (LUFS, BS.1770) | -14.2 | -13.4 | -17.3 |
| A-weighted level (dB) | -19.0 | -20.5 | -24.9 |
| crest factor (dB) | 13.8 | 9.9 | 14.5 |
| centroid (Hz) | 1701 | 1461 | 2026 |
| energy above 6 kHz (dB rel. total) | -27.0 | -33.2 | -28.5 |
| onsets detected | 190 | 207 | 147 |

- G was 3.9 LU louder. Louder usually wins a casual A/B, so the verdict is confounded until the pair is re-heard at equal loudness.
- The cause is the mix chain, not parameters. `Renderer.render` puts one soft clip (`tanh(1.65 x)`) over the whole mix, which gives G its low crest (9.9 dB). The latest ensemble sums stems that are each soft-clipped, so it keeps a 14.5 dB crest and a 1.16 peak; the common peak normalisation then pulls it down by 2.3 dB. Putting the same latest stems through one joint soft clip gives crest 10.4 dB (`stage_g.json`).
- Latest is brighter: centroid +565 Hz, more air, and fewer detected onsets (147 vs 207: the quiet woodblock and pluck events are less distinct).
- Per instrument (G / latest, `stage_e.json`): woodblock centroid 3087 / 4169 Hz and attack ratio 4.1 / 1.4 dB; drum centroid 373 / 592 Hz; bass centroid 113 / 150 Hz and 20 dB decay 0.1 / 0.0 s; tone centroid 349 / 580 Hz and 29 / 130 onsets (spurious), crest 15.0 / 10.1 dB. RMS balancing hides these, because equal RMS is not equal presence.

## Rollback and ablation

Instrument swaps in the mix (`stage_e.json`, full clip against the original; lower is better; G 0.425, latest 0.590 fmetric):

| change | fmetric | multiscale_spec | perceptual |
| --- | --- | --- | --- |
| latest with G woodblock | 0.449 | 4.47 | 0.432 |
| latest with G flute | 0.579 | 6.74 | 0.404 |
| latest with G bass / drum / tone | 0.587 / 0.586 / 0.586 | 6.76 / 6.75 / 6.76 | 0.482 / 0.477 / 0.475 |
| G with latest woodblock | 0.568 | 6.71 | 0.392 |
| G with latest bass / drum / tone / flute | 0.428 / 0.428 / 0.430 / 0.439 | 4.42 / 4.42 / 4.43 / 4.46 | 0.344 / 0.348 / 0.353 / 0.416 |

Inside the woodblock (latest with one G group): tails 0.454, gains 0.489, noise_bw 0.543, room 0.590, which puts the cause in the tail gain balance and tail lengths of `drums-noisy-c0`, then its noise band shapes. Parameter-group rollback per stem against G's stem (`stage_d.json`, multiscale_spec distance to G; base value in brackets): bass (0.52): room 0.21, gains 0.43, tails 0.41; drum (1.63): tails 0.45, gains 0.70, noise_bw and room make it worse (3.59, 1.89), so the groups interact and cannot be rolled back one at a time; woodblock (10.1): tails 5.1, noise_bw 5.8, gains 7.8; tone (0.85): tails 0.27, room 0.53. Single groups close only part of each gap, so each class preset should be judged as a whole. Equal-loudness renders of all variants for the opening are in `scratch/m23-1-out/audit/renders/` for a later blind test.

## Does the score match the verdict?

- At the mix level, yes: G beats latest on 5 of 6 dimensions and fmetric (0.435 vs 0.608; 0.593 after matching latest to G's LUFS).
- Per stem against the aligned Demucs stems (a proxy, `stage_c.json`): G is better for bass (fmetric 0.064 / 0.076), drums plus woodblock (0.418 / 0.636), and pluck plus flute (0.137 / 0.176). For the tone alone the score is a tie (multiscale 3.34 / 3.27, onset 0.90 / 0.81 favours latest), although the ear heard G's pluck as better. The pluck is where the score is blind.
- Level sensitivity: the ranking depends on gain. fmetric of latest improves down to about -6 dB and it beats G at -12 dB (0.70 vs 0.79), so the protocol (match to the clip's RMS) picks the level that is bad for latest.
- Blind spots (G mix, `stage_c.json`): muting the tone changes fmetric by 0 %, a 12 dB cut of the tone by 0 %; muting the drum +7 %; muting the bass +19 %; muting the woodblock +126 %; smearing all transients by 6 ms +240 %; shifting drums by 10 ms +9 %, 30 ms +56 %.
- Cause (`stage_f.json`): the loss is the mean squared log-magnitude over all STFT bins up to 9 kHz. 0 to 500 Hz (bass, drum body, pluck) holds 5 % of the bins and 9 % of the loss; above 2 kHz holds 78 % of the bins and 66 %. A 6 dB change of the 0 to 150 Hz band moves fmetric by under 1 %. So the search is rewarded for matching noise bands and cannot see the bass, drum and pluck character the ear prefers.

## Recommendations (not done here)

1. Re-test G against latest at equal LUFS through one joint soft clip, blind, before concluding anything about timbre.
2. Do not use the class presets as they are for Marinas. If class fits continue, forbid gains on the bound, keep each preset's room tied to the shared room, and fit against cleaner references than Demucs stems.
3. Replace the loss for later work with one that weights octaves or Bark bands equally, adds per-instrument stem terms, and has an onset and attack term; keep the 6 dimensions separate and add a loudness-matched check.
4. Render every candidate through the same chain (joint soft clip, equal LUFS) and put it in the blind page of part E.

## Blind test 1 result

The user rated G 3.5 to 4 out of 5 ("a bit like the original"), and both latest renders (joint clip chain and as-heard) 1.5 out of 5, at equal loudness. So loudness and the joint clip chain were not the cause of the gap. The scorer also preferred G (5 of 6 dimensions, fmetric 0.435 against 0.608, lower is better), so it did not contradict the ear on the order. But the ear gap (G 3.5 to 4 out of 5, latest 1.5 out of 5) is far larger than the score gap, so the score is not a safe measure of how much better G sounds.
