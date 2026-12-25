# t1 drums from Claude Duet, round 3: import and checks

The synthesized drum layer for t1 that came out of the user's Claude Duet task "复刻 t1 的鼓和打击乐" (2026-12-24), imported and measured on 2026-12-25 for mission M100. The files are in [../../drums/t1-duet-r3/](../../drums/t1-duet-r3/README.md).

**Summary**

- The layer rebuilds from the two JSON files alone and equals Duet's listening files down to mp3 coding noise. Sample-exact identity cannot be shown, because Duet sent mp3 only.
- Nothing in the bundle holds game audio, the two mp3 files included.
- Under v3.5's pitched parts it scores 79.1% on `ear_score.py` over all 28 bars, against 66.0% for the sample kit (M95) and 63.9% for the synthesized kit of M90, round 14. On bars 5 to 20 it scores 77.0%, v3.5 with its slices of the recording 80.6%.
- `check_part.py` fails it: three of seven parts pass. It lacks hits in two places only, the bottom octave in bars 21 to 28 and the low end in bars 13 to 20. The M95 and M90 kits lack hits in every part.
- The check list does **not** see the Duet finding (v3.5's slice recipe is wrong in bars 5 to 12). A direct level measurement does.
- **None of this is proof.** Round 3 is not judged by ear. Four listening items went on the queue at 14:11 UTC.

## What came in

`fm1-t1-drums-handover.zip`, 3,561,795 bytes, sha256 `ddc24ca708d170496a0a28806082e2b155413494993629220d657005809a5740` (checked before unpacking). 39 files: the kit (127 voices), the note list (501 hits, 84 low drum notes, 32 kick notes), a drum MIDI file (1166 notes), 32 scripts, two docs, two mp3 files.

- The two JSON files hold parameters only. The longest list of numbers in either is 26 values, so no waveform is stored in them.
- `render_drums.py` and `synth.py` were read before their first run: they import numpy, scipy, soundfile and librosa, read the two JSON files and write the WAV. Nothing else.
- The other 30 scripts are Duet's analysis. They read the original recording and pickles from `/home/user/work/...` and were not run.

## Rebuild

Commands are in the [folder's README](../../drums/t1-duet-r3/README.md). `render_drums.py` prints `peak 0.784`; 8 seconds, 1.7 GB peak memory. v3.5 with this layer in place of the slices (`render3.py` in a restored working folder) prints `peak 0.825`. The same restore rendered v3.5 itself to the sha256 of the calibration set's copy, so the pitched parts are v3.5's.

Against Duet's two mp3 files (192 kbps, written by ffmpeg's Lavf 60.16), with the gain of Duet's `export_r3.py` (+0.636 dB) applied to the local rebuild. "Own mp3" is the local rebuild sent through the local ffmpeg's mp3 step and back.

| | Whole track | Drums only |
|---|---|---|
| Length | 2,989,084 samples, equal | 2,962,625 samples, equal |
| Offset | 0 samples | 0 samples |
| Duet mp3 minus local WAV, below the signal | 29.7 dB | 30.2 dB |
| Own mp3 minus local WAV, below the signal | 29.7 dB | 29.4 dB |
| The same below 4 kHz: Duet, own | 42.8 dB, 42.7 dB | 41.0 dB, 41.3 dB |
| Per bar, Duet's residual against the own mp3's | within 0.2 dB in every bar | 0.5 to 1.0 dB lower in every bar |

The difference between Duet's file and the rebuild is as large as what mp3 coding alone does to the rebuild, in every bar. That is the strongest statement an mp3 allows. Two encoder versions do not give identical samples, so "sample-exact" stays unproven; ask Duet for a WAV or a hash if it matters.

## Game audio check

Duet states the bundle holds none. Checked, because the repo is public:

- Per bar, the local rebuild was taken out of Duet's decoded mp3 and out of the original (least squares), and the two leftovers were correlated. A copy of the recording mixed in would show there.
- Whole track: largest correlation in any bar 0.022, the own mp3 as baseline 0.026. Implied share of the original at most -63.6 dB (baseline -66.4 dB).
- Drums only: 0.027 against 0.027; at most -61.7 dB (baseline -66.5 dB).

No trace beyond the baseline. The mp3 files still stay local, like all audio in this experiment; only JSON, MIDI (LFS), scripts and docs are committed.

One thing to know: the synthesized layer follows the original's waveform closely where the low drum dominates (correlation 0.85 to 0.92 per bar in bars 1 to 4). That comes from partials fitted with their phase, not from stored audio. It is a close parametric copy of this recording's hits, not a kit of general instruments.

## Scores

`tools/ear_score.py score --track t1`, higher is closer. No version below plays the recording except v3.5, which is scored on bars 5 to 20 only. `tone` is not shown: it has ranked pairs against the ear.

| Version | 1-4 | 5-8 | 9-12 | 13-20 | 21-28 | All bars | Bars 5-20 only |
|---|---|---|---|---|---|---|---|
| **v3.5 + Duet drums r3** | 71.3% | 82.2% | 76.7% | 74.6% | 87.2% | **79.1%** | **77.0%** |
| v3.6 + sample drums (M95) | 67.6% | 61.7% | 63.8% | 74.1% | 60.5% | 66.0% | 68.4% |
| v3.6 + synthesized drums, round 14 (M90) | 66.1% | 54.9% | 61.9% | 77.6% | 54.6% | 63.9% | 68.0% |
| v3.6 + synthesized drums, round 1 (M90) | 34.8% | 47.5% | 53.4% | 70.7% | 49.4% | 53.8% | |
| v3.5 with slices of the recording | not scored | 87.9% | 80.6% | 76.9% | not scored | | 80.6% |

The four measures for r3 over all bars: hits 70.2%, modulation 76.7%, stereo 82.7%, semitone spectrum 86.8%. Its weakest cell is modulation in bars 1 to 4, 30.5% (M95 47.5%, round 14 39.8%).

Reading it:

- r3 is 13 to 15 points above both earlier kits over all bars, more than the 12.6 points that separate round 14 from the version the ear accepted. The M95 and M90 mixes sit on v3.6's instruments, r3 on v3.5's, so part of the gap may not be drums.
- On bars 5 to 20 r3 is 3.6 points under v3.5 with slices. By the rule in [score-calibration.md](score-calibration.md), a drop of more than a point or two is a reason to look before the user listens.
- In bars 13 to 20 all versions are within 3.5 points and round 14 is on top. The score cannot rank them there.

## Check list

`tools/check_part.py check --track t1 --original-audio none --all-reasons`. Faults are hits missing, extra or more than 6 dB too quiet, per bar; a section fails above 0.85 over the original's own figure.

v3.5 + Duet drums r3, whole mix:

| Part | Result | Failed checks | Faults per bar: 1-4, 5-8, 9-12, 13-20, 21-28 |
|---|---|---|---|
| sub, 30-88 Hz | FAIL | hits, partials | 0.00, not checked, not checked, not checked, **2.62** |
| low-drum, 30-260 Hz | PASS | | 0.00, 0.00, 0.00, 0.62, 0.75 |
| mid-drums, 200-800 Hz | PASS | | 0.50, 1.00, 0.75, 0.75, 0.38 |
| slap-ring, 330-3300 Hz | FAIL | partials | 0.00, 0.00, 0.25, 0.38, 0.00 |
| hat, 1.5-11 kHz | PASS | | 0.00, 0.00, 0.00, 0.50, 0.00 |
| hat2, 7-11 kHz | FAIL | decay | 0.50, 0.00, 0.00, 0.25, 0.00 |
| bass, 30-165 Hz | FAIL | hits | not checked, 0.25, 0.25, **1.50**, not checked |

Level and stereo pass in every part (level within 1.2 dB, stereo within 1.9 dB except hat2 in bars 13 to 20 at -4.4 dB, where v3.5 with slices shows -4.3 dB). Timing passes in every part.

What fails:

- **sub, bars 21 to 28:** 13 hits missing, 5 extra, 3 too quiet. Missing on steps 6 and 14 of most bars (the original's hit is about 45 ms before the step); step 1 is 6 to 8 dB too quiet in bars 22, 23 and 26. The kick's strongest partial is 61 Hz against 63 Hz (4.4%, limit 3%, provisional). Duet's own notes say the same region is its weakest: "bars 21-28 sit further from the original than bars 1-4, mostly below 900 Hz".
- **bass band, bars 13 to 20:** 11 hits of the original missing and 1 extra (v3.5 with slices: 0.38 a bar). Bars 13 to 20 reuse the synthesized bars 23 and 24, so this is the same low-end gap seen under the pitched parts.
- **slap partials:** on the catalogued slap (bar 2 step 2) the rebuild's strongest partial is 1915 Hz, the original's 822 Hz, and the rebuild has one at 482 Hz the original lacks. The ringing drum (bar 1 step 10) is 5% off.
- **hat2 decay:** 6 of 8 notes with room to ring fall 12 to 16 dB further than the original before the next hit, all in bars 1 to 4 on steps 5 and 13. The other parts show the same on steps 5, 8 and 13 of bars 1 to 4 (12 to 22 dB) without failing. Those are the steps without a hat: the rebuild is quieter than the original between hits there.

The drum layer alone (`--stem`, drum-only bars 1 to 4 and 21 to 28): hits pass in every part but sub (2.75 a bar in bars 21 to 28); low-drum passes; mid-drums, slap-ring, hat and hat2 fail on decay (0.41, 0.36, 0.50, 0.75 of the notes cut short, limit 0.3), slap-ring and sub on partials.

Against the others, whole mix:

| Version | Parts that pass | Parts that fail on hits | Worst section, faults per bar |
|---|---|---|---|
| **v3.5 + Duet drums r3** | 3 of 7 | 2 (sub, bass) | 2.62 (sub, bars 21-28) |
| v3.6 + sample drums (M95) | 0 of 7 | 7 | 8.25 (sub, bars 21-28) |
| v3.6 + synthesized drums, round 14 (M90) | 0 of 7 | 7 | 8.38 (sub, bars 21-28) |
| v3.5 with slices, bars 5 to 20 only | 6 of 6 | 0 | 0.75 (mid-drums, bars 5-8) |

The low drum that M95 lacks in bars 1 and 2 is there in r3: sub and low-drum show 0.00 faults a bar in bars 1 to 4.

## The Duet finding and the check list

Duet found that v3.5's slice recipe is wrong for the kit sounds in bars 5 to 12: a loud tuned-drum hit on step 2 of even bars (counted from 0; step 3 as the check list counts) is missing, and other hits are 2 to 5 dB off.

**The check list does not see it.** For v3.5 with slices it passes mid-drums in bars 5 to 12 (0.75 and 0.25 faults a bar) and lists no missing hit on step 3 of bars 6, 8, 10 or 12. Two reasons:

- v3.5's trims partly fill the spot (Duet notes +5.8 dB in 700 to 1400 Hz there), so the band's level rises enough to count as a hit.
- The other differences are under 6 dB, the check's own limit for "too quiet".

In the check list's eyes r3 is no better than the slices in that band and those bars: 1.00 and 0.75 faults a bar against 0.75 and 0.25 (three hits missing on step 15 of bars 6, 8 and 10 are new).

A direct measurement does see it (`drums/t1-duet-r3/tools/spots.py`: level in each sound's own band, 70 ms after the step, whole mix minus original, mean of the four bars):

| Spot (steps from 0) | v3.5 with slices | v3.5 + Duet r3 | M95 | Round 14 |
|---|---|---|---|---|
| tuned drum, even bars, step 2 | -2.3 dB | +1.0 dB | -2.1 dB | -3.5 dB |
| tuned drum, odd bars, step 14 | +3.3 dB | -1.6 dB | -0.4 dB | +0.1 dB |
| conga, even bars, step 6 | +3.3 dB | -0.9 dB | +2.1 dB | +2.4 dB |
| conga, odd bars, step 12 | +2.2 dB | +0.2 dB | -0.8 dB | +2.3 dB |
| slap, odd bars, step 15 | -0.9 dB | -0.5 dB | -2.0 dB | -1.4 dB |
| slap, even bars, step 1 | +0.3 dB | -0.2 dB | +0.4 dB | -1.1 dB |
| ringing drum B, even bars, step 7 | -1.5 dB | -1.1 dB | -1.3 dB | -2.0 dB |
| ringing drum B, odd bars, step 10 | -1.1 dB | -0.7 dB | -1.1 dB | -0.7 dB |

v3.5 with slices spans -2.3 to +3.3 dB, r3 -1.6 to +1.0 dB. That agrees with Duet's direction; Duet's own figures (-1.2 to +1.4 dB for round 3) use its reference hits and are not reproduced here. The user called v3.5 "Sounds right now" with those offsets in it, so whether 2 to 3 dB at these spots can be heard is open.

For the check list this is a known kind of miss: a fault of level inside a busy band of a full mix. A row for "level at each catalogued hit" would catch it; it is not built.

## Waiting on the ear

On the listening queue (`experiments/stone-age-track-review`, port 8799) since 2026-12-25 14:11:37 UTC, mission M100. Each plays the original (A) and v3.5 with the r3 drums (B), level-matched, and asks whether B sounds the same as A. Default if no answer comes: A, meaning not there yet, and v3.5 keeps its slices.

| Item | Bars | Check shown on the card |
|---|---|---|
| `m100-r3-bars-1-4` | 1 to 4 | fail: slap partials, quiet gaps |
| `m100-r3-bars-5-12` | 5 to 12 | pass |
| `m100-r3-bars-13-20-b` | 13 to 20 | fail: low end lacks hits (added 14:14:02; it replaces `m100-r3-bars-13-20`, whose card miscounted the hits) |
| `m100-r3-bars-21-28` | 21 to 28 | fail: bottom octave lacks hits |

Earlier verdicts from Duet's handover, both on earlier rounds: bars 1 to 4 of round 1 "像"; the whole track of round 2 "有些地方还不是特别像". They are in [ear-verdicts.md](ear-verdicts.md).

This skips the fixed listening order (single hits before parts before the whole track): the items were asked for as sections of the whole mix. If the answers are mixed, the next step is single hits of the failing sounds, not another full round.

## Not done

- r3 is not in `calibration/parts.json` or `calibration/pairs.json`. Add it as a run and a pair when its verdict arrives.
- The 117 per-hit voices are not grouped into instruments (Duet's open point). The MIDI's note numbers are a rough choice.
- No check that the trims of bars 9 to 20, taken from v3.5's table, still fit a layer whose hits were re-levelled.
- Duet's analysis scripts were read for what they import and open, not run or verified.
