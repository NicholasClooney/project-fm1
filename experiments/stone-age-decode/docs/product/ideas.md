# Ideas

Ideas the user raised, taken from the handover's record of 2026-12-23 and added to as work goes on.

| Idea | Status | Outcome |
|---|---|---|
| Decode the shortlist's music into instruments and MIDI-style notes, separate parts, right instrument per part | open | t1 v3.5 confirmed as base, t0 v2 unfinished, eight tracks not started |
| Rebuild one simple track first as a listening test | done | t1, v1 to v3.5 |
| A fresh approach that does not look at the older Stone Age research | done | only `lib/fm1-core` was used; comparing with the older research is the user's decision |
| Use a similarity measure, and improve without the user's input | tried | tone score and fitting loop; the score misses what the ear hears (see the guide). 2026-12-25: 22 measures tested on the six pairs the ear has ranked; the tone score and 17 others dropped, a combined score of four kept as a filter only, in `tools/ear_score.py` ([research](../research/score-calibration.md)). A check list per part followed the same day: `tools/check_part.py` prints pass or fail with reasons, among them every missing or extra hit with its bar and step, after the user heard M95's low drum lack hits no check had caught ([results](../research/part-check-results.md)); it misses the v3.4 bass run and v3's choked mallet |
| Use the FM1 simulator for the bass | done | t1's bar-start bass notes play on a fitted FM1 voice; never tried on the real FM1 |
| Review page with a note timeline, each instrument's notes and track on/off | open | built in a separate task (`experiments/stone-age-track-review`); this work exports its files |
| Use t1 as the base, find which tracks share its instruments, start with the closest | done | survey in the research log; order t0, f0, then d1 / f1 / b0 |
| Do for t0 what worked for t1 and use the scoring system | tried | t0 v2; not yet judged in detail |
| Find where the "vocal" in t0 v2 comes from | open | likeliest the built lead of bars 5 to 12; not checked against the user's ear |
| Research notes, scripts and workflow in the repository | done | this experiment |
| A blog post and social posts about the work | open | nothing written or published |
| Hear t1 v3.5 with its bass rendered straight from the FM1 voice files on the simulator | done | `tools/t1_bass_from_syx.py`; matches the cached bass to 63 dB below the signal ([research](../research/t1-bass-from-syx.md)); not yet judged by ear |
| The bar-start bass and the low keyboard are one instrument: play both on one voice with pitch bend | tried | t1 v3.6 ([research](../research/t1-v3.6.md)): measurements agree (about 80%), tone score unchanged at 98%; pending the user's ear, v3.5 stays the base until then |
| Keep an FM1 voice for the low part on real hardware, now that t1 v3.6 uses none | open | not decided; v3.5's scoop voice files stay in `handover/` |
| Send the FM1 bass voice to the real FM1 | open | the user's call; SysEx safety limits were not read |
| Rebuild the drums as notes instead of reusing slices of the recording | open | needed before any recreation can be published |
| Rebuild t1's drums and percussion as synthesized voices in a Claude Duet task ("复刻 t1 的鼓和打击乐", 2026-12-24), then send the result to the FM1 project for review | tried | round 3 imported 2026-12-25 into [drums/t1-duet-r3](../../drums/t1-duet-r3/README.md): 127 voices, note list, drum MIDI. Rebuilds to Duet's listening files within mp3 coding noise, holds no game audio. `ear_score.py` 79.1% over all bars (M95 sample kit 66.0%, M90 round 14 63.9%); `check_part.py` fails it in the low end of bars 13 to 28. Round 1 (bars 1 to 4) "像", round 2 "有些地方还不是特别像"; round 3 waits on the ear, four items on the listening queue ([research](../research/t1-duet-drums-r3.md)) |
| Rebuild the drums as notes instead of reusing slices of the recording | tried | t1 only, as a sample kit (next row); not yet judged by ear, the other tracks not started |
| Play t1's drums from freely licensed drum samples, not FM and not slices of the original | tried | `tools/t1_sample_drums.py` with two free SoundFonts; 67% tone score in the v3.6 mix against 98% for slices ([research](../research/t1-sample-drums.md)); not yet judged by ear |
| Publish transcriptions and the t1 v3.5 simulator bass | done | JSON in Git, binaries in LFS, recordings and pickles kept local |
| Turn the music reverse-engineering into its own project, with this video as a demo to learn from: https://youtu.be/Ct6BUPvE2sM | idea | raised by the user 2026-12-24; not started, the video was not watched by an agent |
| More showcase candidates for the music reverse-engineering project: "a2o lite neon" and https://youtu.be/C32XiyRpUtI | idea | raised by the user 2026-12-25 with the own-project row above; not looked into yet, video not watched by an agent |
| Re-evaluate the process so it is smoother for the human: listening and relaying verdicts take too much of the user (2026-12-25) | tried | review on branch `m97/process-review` (not landed). Decided 2026-12-25: fixed listening order in [AGENTS.md](../../AGENTS.md); verdict ledger in [ear-verdicts.md](../research/ear-verdicts.md); answers by buttons (A / B / same, plus a note); rounds that fail the automatic checks are still shown to the user; a listening session about every half day |
| One listening-queue page for everything waiting to be heard, with verdict buttons (2026-12-25) | approved | not started; starts after the user has used M95's two-bar page |
| Release the decode work as a standalone, polished public project: a workflow where anyone puts in a track and gets back the instruments, their sounds and all the notes | approved | raised by the user 2026-12-25; extends the own-project row above. Designed with the user the same day (M101): new public repository, close is done, short instrumental music in v1, free-sample drums by default, Stone Age work paused until the tool works ([decision](../decisions/standalone-decode-project.md), [plan](standalone-decode-plan.md)). Not built |
| Try songs with vocals in the decode project: is separating the voice hard? (2026-12-25) | idea | the first experiment after v1: split the vocal off with an open tool, keep it as a stem, decode the rest ([decision](../decisions/standalone-decode-project.md)) |
| A review page to check the sample kit's instrument matches by ear, with verdicts, notes and other candidates to pick | done | `tools/t1_sample_review.py`, served locally ([research](../research/t1-sample-drums.md)); verdicts not yet given |
| Count the hits of the sample drum layer against the original per band and bar, and add the ones it lacks | tried | 147 missing hits down to 96; low and middle bands closed, sub thump and high ticks open ([research](../research/t1-sample-drums.md#hit-count-against-the-original)) |
