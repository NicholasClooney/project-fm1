# Check list per part: results

`tools/check_part.py` checks one part of a rebuild against the original and prints pass or fail with reasons. Built 2026-12-25 for mission M98 (part 2), on the detector that passed the ear test of [score-calibration.md](score-calibration.md). No listening file came out of it.

**Summary**

- One command, one row per check and part: missing and extra hits with bar and step, hits that are too quiet, late hits, notes cut short or ringing on, level per section, stereo placement, partials of the catalogued hit, note count against the melody.
- It reports what the ear reported in [ear-verdicts.md](ear-verdicts.md): t1 v3.5 passes every part, both synthesized drum kits and the sample kit fail every part, the sample kit's low drum lacks hits in bars 1 and 2, and t0 v3 fails five parts where v2 fails two.
- It misses the bass run of t1 v3.4 and the choked mallet of t0 v3. Both are faults of one voice inside a busy band of a full mix.
- **A pass is a filter, not proof.** The limits come from ten versions of two tracks. A round that fails is still shown to the user (decided 2026-12-25).

## The command

From `experiments/stone-age-decode`, with the local audio in `scratch/calibration-set` (see [score-calibration.md](score-calibration.md#the-audio)):

    scratch/venv/bin/python -I tools/check_part.py check --track t1 --original-audio none <mix.wav>
    scratch/venv/bin/python -I tools/check_part.py check --track t1 --original-audio 1-4,21-28 --part bass <mix.wav>
    scratch/venv/bin/python -I tools/check_part.py check --track t1 --original-audio none --stem --part sub --part low-drum <drum layer.wav>
    scratch/venv/bin/python -I tools/check_part.py runs --markdown
    scratch/venv/bin/python -I tools/check_part.py calibrate

- A **part** is a frequency band over a range of bars, defined in `calibration/parts.json`. Without `--part` every part of the track is checked. A mix cannot be split further than its bands: a part's row also holds whatever else sounds in that band.
- `--original-audio` is required. It names the bars where the render plays the recording, for the whole mix (`1-4,21-28`), for one kind or one part (`drum=5-20`, `bass=5-8`), or `none`. Those bars are never checked; a part with no other bar prints "plays the recording (by construction), not checked".
- **Both sides are measured on the original's scale.** A hit that is there but more than 6 dB too quiet is reported. A mix is first matched in level to the original over its rebuilt bars; a file given with `--stem` is taken at the level it has.
- `--stem`: the file is one layer alone. Only parts with `solo_bars` are checked, and only there (t1: the drum-only bars 1 to 4 and 21 to 28), because elsewhere the original's band holds the other instruments too.
- `--note-count mallet=289` gives the number of notes the rebuild plays in a part, for the melody check.
- The exit code is 1 when a part fails. `--all-reasons` lists every hit.
- `runs` checks every version listed under `runs` in `calibration/parts.json`; `calibrate` prints the figures the limits below were set from.
- One mix takes about 4 seconds and 1.5 GB; `runs` and `calibrate` about 25 seconds and 2.4 GB each. Run at most two at once.

Output for the low end of the sample drum layer (M95), shortened:

    sub (bottom of the low drum, kick from bar 21; ..., 30-88 Hz), bars 1-4,21-28: FAIL
      FAIL hits      101 in the original, 33 in the rebuild: 57 missing, 2 extra, 30 too quiet; worst section bars 21-28 with 8.62 per bar (limit 0.85 above the original's own 0.40)
             - bars 1-4: 5.00 per bar FAIL
             - bars 21-28: 8.62 per bar FAIL
             - too quiet by 9 dB: bar 1 step 4
             - too quiet by 9 dB: bar 1 step 8
             - missing: bar 1 step 10
             - missing: bar 1 step 12
             - too quiet by 10 dB: bar 2 step 1
             ...
      PASS level     worst section -2.2 dB in bars 21-28 (limit 2.7 dB)

Steps count from 1 on the swung sixteenth grid (off-sixteenths at 0.30 and 0.80 of a beat). A time is added when the hit lies 15 ms or more off the step.

## The checks

A hit is found as in part 1 (`ear_score._band_hits`, the one measure that agreed with the ear on every pair): the band's level rises 6 dB within 9 ms to within 25 dB of the loudest level of the **original's** band. Two things were added. The level is measured on the original's scale for both sides. And a clear hit of one side is matched by any faint hit of the other (3 dB, 31 dB), within 80 ms: without that, a hit on the detector's edge was reported in the original against its own repeat several times a bar.

| Check | What it reports | Fails when |
|---|---|---|
| `hits` | every hit of the original the rebuild lacks, every hit it adds, every hit more than 6 dB too quiet, each with bar and step | a section has more than 0.85 per bar above the floor |
| `timing` | hits more than 30 ms early or late | more than 0.5 per bar above the floor |
| `decay` | notes that have fallen 10 dB further than the original's before the next hit (cut short), or 10 dB less (ringing on) | more than 0.3 of the notes with room to ring, above the floor |
| `level` | the band's level per section against the original | a section is more than 2.7 dB off |
| `stereo` | left minus right of the band per section | a section is more than 4.6 dB off |
| `partials` | the partials within 6 dB of the strongest, in the catalogued hit and at the same place in the rebuild | one has no partner within 3% (provisional) |
| `notes` | the rebuild's note count against the melody's | fewer notes than the melody, or more than 3.5 times as many |

The **floor** of a part is what the check shows for the original against its own repeated bars (the `repeats` of `calibration/pairs.json`, each bar "rebuilt" by the bar it repeats). No rebuild can be expected to do better, so it is taken off before the limit applies. It is measured at every run.

## How the limits were set

From `calibrate`, 2026-12-25. Accepted: t1 v3.5 and v3.5 with the syx bass (bars 5 to 20). Rejected: the two synthesized drum kits (round 1 and 14) and the sample kit of M95. Each limit sits halfway between the worst part of an accepted version and the nearest rejected figure. All figures for hits, timing and decay are above the floor.

| Limit | Floor (own repeat) | Accepted, worst part | Rejected | Limit | How sure |
|---|---|---|---|---|---|
| hits per bar, worst section | 0.04 to 1.00 | 0.46 | every part of all three kits is at 1.25 or more (up to 8.2) | 0.85 | a clean gap |
| late hits per bar | 0 to 0.83 | 0.38 | worst part of each kit: 1.06, 0.86, 0.57 (0.83 for the layer alone) | 0.5 | catches some parts only; the kits overlap the accepted figures in others |
| notes cut short or ringing, share | 0 to 0.13 | 0.11 | worst part of each kit: 0.87, 0.50, 0.73 | 0.3 | the same |
| level per section, dB | none (the repeat is the same audio) | 2.04 (t0 v2), 1.80 (t1 v3.5) | t0 v3 in bars 21 to 28: 3.30 to 7.15; round 1: up to 4.41; round 14: 1.68 | 2.7 | cannot catch round 14, which was fitted on level |
| stereo per section, dB | none | 4.28 | worst part of each kit: 6.53, 4.85, 4.98 | 4.6 | weak: the gap is 0.6 dB |
| note count over the melody's | | 1.0 (t0 v3: 23 of 23) | 12.6 (t0 v2: 289 for 23) | 3.5 | two cases only; the geometric mean of them |
| partials, % | 0 on four of six hits | none: no rebuilt drum has been accepted | 18 to 45 on the kits' slap and conga | 3 | **not from data**: the first guess of the process review, kept until a drum sound is accepted |

The hits limit was set on t1 and is tight on t0. t0 v2, which the ear preferred but never called right, reaches 0.83 in its highs and 0.75 in the mallet band, just under the limit; t0 v3's shaker fails at 0.96 and its low-mid passes at 0.83. Read a t0 figure between 0.6 and 1.0 as undecided. The same holds for the sample kit's low drum on partials (3.85% against a limit of 3% that is not from data).

Three figures define a fault and were not tuned: 6 dB for a hit that is too quiet (the detector's own rise), 30 ms for a late hit (the review proposed 15 ms, v3.4's notes were 50 ms late), 10 dB for a note cut short.

`sub` (30 to 88 Hz) is checked in the drum-only bars alone. In bars 5 to 20 the bass fills that band, and t1 v3.5 showed 1.4 hits per bar there against the ear's "Sounds right now", so those bars are left to the `bass` part.

## Results

`runs --markdown`, 2026-12-25. Bars that play the recording are left out: t1 v3.4 to v3.6 with slices are checked on bars 5 to 20, t0 v2 on bars 5 to 20, t0 v3 on bars 5 to 28. The synthesized and sample kits hold no recording and are checked on all bars.

| Version | Ear | Parts that pass | Parts that fail (failed checks) |
|---|---|---|---|
| t1 v3.5 | "Sounds right now" | low-drum, mid-drums, slap-ring, hat, hat2, bass | none |
| t1 v3.5, syx bass | "sounds exactly like og" | the same six | none |
| t1 v3.4 (reconstructed) | bass run "muddy and also a little bit noisy" | the same six | none: **missed** |
| t1 v3.6, slice drums | not heard | the same six | none |
| t1 v3.6, synthesized drums, round 1 | "pretty bad" | none | sub (hits, timing, decay, level, stereo, partials); low-drum (hits, timing); mid-drums (hits, level); slap-ring (hits, level, partials); hat (hits, level); hat2 (hits, decay, level); bass (hits, timing) |
| t1 v3.6, synthesized drums, round 14 | "感觉 t3.6+ 也不怎么行" | none | sub (hits); low-drum (hits); mid-drums (hits, stereo); slap-ring (hits, partials); hat (hits); hat2 (hits, timing, decay); bass (hits, timing) |
| t1 v3.6, sample drums (M95), mix | low drum in bars 1 and 2 lacks hits of the original | none | sub (hits, stereo); low-drum (hits, partials); mid-drums (hits, partials); slap-ring (hits, partials); hat (hits, timing); hat2 (hits, decay, stereo); bass (hits) |
| t1 sample drum layer alone (M95) | the same | none | sub (hits, stereo); low-drum (hits, timing, partials); mid-drums (hits, decay, partials); slap-ring (hits, decay, partials); hat (hits, timing, decay); hat2 (hits, timing, decay) |
| t0 v2 | much better than v3; the mallet from bar 13 "quite far off in pitch" | deep-drum, low-mid, lead, upper-mid, highs | mallet (notes); shaker (hits) |
| t0 v3 | worse than v2 as a whole | low-mid, lead, mallet | deep-drum (hits, timing); mid-ending (hits, level); upper-mid (hits, level); highs (hits, level); shaker (hits) |

Against the ledger:

- **t0 v2 better than v3: agrees.** v2 fails two parts, v3 five. v3's failures are the synthesized deep drum (18 hits missing, 27 off time) and bars 21 to 28, which are 3.3 to 7.2 dB short from 430 Hz to 6 kHz. v2's deep drum, lead and the bands of its drum layer pass, as the ear said of its drums.
- **v2's mallet off: agrees, by note count only.** 289 notes for a melody of 23. The counts are those of `docs/research/t0-v2-vs-v3.md` on branch `m91-1/t0-v2-vs-v3`, not counted again here.
- **Synthesized drums bad: agrees.** Every part fails on hits in both rounds. Round 14 passes level everywhere, which is why its score rose; it still lacks 26 hits of the low drum and 28 of the slap band.
- **The syx bass like the original: agrees.** Both v3.5 files pass, with the same figures.
- **M95's low drum lacks hits in bars 1 and 2: agrees.** In 30 to 88 Hz the layer has no hit on steps 10 and 12 of bars 1 to 4, and its hits on steps 1, 4 and 8 are 8 to 10 dB too quiet: five faults a bar. From 30 to 260 Hz the same bars pass (0.75 a bar, two extra hits on step 15), so the low drum is struck where it should be and its bottom octave is missing. Bars 21 to 28 lack hits in both bands (in 30 to 260 Hz mostly on steps 1, 5 and 13, where the layer's hit comes 30 to 80 ms away from the original's).

Where it does not agree, or cannot say:

- **t1 v3.4 passes.** Its bass part shows 0.50 faults a bar against 0.25 for v3.5, under the limit, and fewer late hits than v3.5. The two late notes and the buzz above 900 Hz are not caught. Part 1 found the same of every measure.
- **t0 v3's mallet passes.** Its short notes are cut off at the next note, but in the mix the band's level between the notes is held up by the drums. This needs the mallet layer alone, or the note list.
- **t0 v2's shaker fails** in bars 5 to 12 (12 hits 6 dB or more too quiet). Nothing in the ledger says so; the user called v2's opening fine. Treat it as unconfirmed.
- The ear preferred v2's mallet and plucked string to v3's on the same drums. The checks give no reason for that: note count favours v3, and the other rows pass for both.
- t1 v3.6 with slice drums passes every part and is not heard yet.

## Parts

`calibration/parts.json`, text only. Bands follow the hit catalogue of the t1 drum work and the bands of the t0 comparison.

| Track | Part | Band | Bars | Catalogued hit |
|---|---|---|---|---|
| t1 | sub | 30 to 88 Hz | 1 to 4, 21 to 28 | kick, bar 21 step 1 |
| t1 | low-drum | 30 to 260 Hz | all | low drum, bar 1 step 8 |
| t1 | mid-drums | 200 to 800 Hz | all | conga, bar 2 step 7; tuned drum, bar 2 step 3 |
| t1 | slap-ring | 330 to 3300 Hz | all | slap, bar 2 step 2; ringing drums, bar 1 step 10 and bar 2 step 8 |
| t1 | hat, hat2 | 1.5 to 11 kHz, 7 to 11 kHz | all | none (noise) |
| t1 | bass | 30 to 165 Hz | 5 to 20 | none |
| t0 | deep-drum, low-mid, upper-mid, highs, shaker | 30 to 165, 165 to 430, 1150 to 3000, 3000 to 6000, 6000 to 11000 Hz | all | none |
| t0 | lead, mallet, mid-ending | 430 to 1150 Hz | 5 to 12, 13 to 20, 21 to 28 | none; the mallet's melody has 23 notes |

To add a version: copy the file into the set, add it under `runs` with the bars that play the recording and the ear's words, run `runs --markdown` and `calibrate`, and update this doc. Change a limit only when an accepted version fails or a rejected one passes, and say so here.

## Not done

- No check for slides into pitch, attack time or beating: they need a part alone, which a mix does not give.
- t0 has no catalogued hits, so its partials are never checked.
- The note count is given by hand; the tool does not read a note list.
- The limits were set on the same versions the results table shows. Nothing here has been tested on a version heard after 2026-12-25.
