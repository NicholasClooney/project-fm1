# Ear verdicts

Everything the user has said after listening, in one place, oldest first. Started 2026-12-25 and backfilled from the handover log, the mission logs and the research docs on the mission branches. Text only: no audio belongs here.

- Add a row for every verdict, in the user's own words where they are known, the same day. Quote, do not paraphrase.
- "Source" says where the row was taken from. "main relay" means main passed the words on and no doc held them before this file.
- A verdict on a mix is not a verdict on each part in it. Say what was played.
- Times are UTC unless marked London.

## t1

| Date | Heard | The user's words or verdict | What followed | Source |
|---|---|---|---|---|
| 2026-12-23, 11:38 London | v1 (General MIDI sounds) | about 60% alike; notes roughly right, tone clearly different | own renderer in v2 | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 12:18 London | v2 | close to the original, much more than v1 | | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 13:11 London | v3 | likes it, 95 to 99% close; pan flute quality and one of the bassier sounds still slightly off | pan flute is two beating voices (v3.1) | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 13:26 London | v3.1 | bass and pan flute much better; one tone of the first melody, a few seconds after it enters, is a bit off | v3.2 fixed the mallet's rolled D, which was not what he meant | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 13:39 London | v3.2 | correction: the tone is in the part that enters about 9 seconds in, not the mallet melody | long low G rebuilt as one keyboard-like note (v3.3) | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 13:46 London | v3.3 | the tone at 9 seconds is fixed; the bass notes around 30 seconds are a bit off | bass riff timing, slides and levels (v3.4) | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 13:56 London | v3.4 | right spot, but the fix is "muddy and also a little bit noisy"; the original there sounds like "a really deeply tuned down keyboard instrument" | bass run moved to the low keyboard voice (v3.5) | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 14:26 London | v3.5 | "Sounds right now" (the bass run at 30 seconds) | v3.5 is the base | `handover/RESEARCH_LOG.md` |
| 2026-12-23, about 22:15 | v3.5 | the pan flute lacks the breathy feeling of the original; at 0:43 the original has 4 notes where v3.5 has only 2 or 3 | open, for a later pan flute pass | M90 log; `ideas.md` on `m90-work` |
| 2026-12-23 | v3.5 | suspects the bar-start bass and the low keyboard are one instrument | measured (about 80%), built as v3.6 | `t1-v3.6.md` on `part/m93-v36` |
| 2026-12-23 | v3.5 full mix with the bass rendered from the voice file (M87) | "sounds exactly like og" | accepted | main relay, 2026-12-25 |
| 2026-12-23, 23:47 | v3.6 with synthesized drums, round 1 | sounds pretty bad; before more full renders, compare each drum sound alone with the original | single-hit pairs; rounds 3 to 14 then ran by measure | M90 log; `t1-synth-drums.md` on `m90-work` |
| 2026-12-24 | v3.6 with synthesized drums, round 14 | "感觉 t3.6+ 也不怎么行" | not accepted; the docs on `m90-work` still say "not heard" and are wrong on this | main relay, 2026-12-25 |
| 2026-12-24 | synthesized drums from the Claude Duet task, round 1, bars 1 to 4 only | "像" | Duet went on to the whole track (round 2) | `drums/t1-duet-r3/handover/HANDOVER.md`; heard in Duet, not relayed by main |
| 2026-12-24 | v3.5 with the Duet synthesized drums, round 2, whole track | "有些地方还不是特别像" | round 3 (kit hits of bars 5 to 12 found again); imported 2026-12-25 | `drums/t1-duet-r3/handover/HANDOVER.md`; heard in Duet, not relayed by main |

## t0

| Date | Heard | The user's words or verdict | What followed | Source |
|---|---|---|---|---|
| 2026-12-23, 16:05 London | v1 (automatic) | "ewwww t0 terrible why?! why didn't we get the good results like t1?" | v2, built the t1 way | `handover/RESEARCH_LOG.md` |
| 2026-12-23, 16:39 London | v2 | hears something vocal-like; "where does the vocal comes from" | it is in the original: whoops in bars 21 to 28, reused by v2 as drums | `handover/RESEARCH_LOG.md`; `t0-instrument-split.md` on `m91-t0-instrument-split` |
| 2026-12-23, about 21:40 | v2 | the instruments are wrong; the marimba-like one is completely off in bars 12 to 20 and 25 to 28; the drum layer carries a vocal-like sound | instrument split (M91) | M90 log; `ideas.md` on `m90-work` and `m91-t0-instrument-split` |
| 2026-12-23, 22:41 | v2 on the review page, 8 markers | 0:00 two drums at once, "一种 deep 一种更像是手鼓"; 0:02 "像是三角铁"; 0:05.7 "沙沙 shaker 的声音" (marked a few seconds late); 0:07.7 "好像是另一种手鼓 但也有可能是同一个？"; 0:29.6 "听起来像是弹棉花 那个弦震动的声音"; 0:48.9 "人声 分析一下 容易不 不容易合成的话 就不考虑"; thinks there are fewer than ten instruments | eight instruments measured; marker 4 is a fill of the same hand drums | `scratch/user-notes/t0-v2-markers-2026-12-23.txt`; M91 log |
| 2026-12-23, 23:07 | clips of the doubtful spots | the held C at 0:28.2 is the flute's last note; marker 6 is the mallet; the on-beat strokes from bar 13 are the same shaker; no change heard in the deep drum at bar 21 | used in v3 | M91 log; `ideas.md` on `m91-t0-instrument-split` |
| 2026-12-23 to 24 | the same | the whoops are dropped everywhere, also inside drum slices; the high ring in bar 26 belongs to the mallet's long C5, it is not a triangle | used in v3 | `t0-v3.md` on `m91-t0-instrument-split` |
| 2026-12-24, before 11:45 | v3 against v2 | v2 sounds much better than v3 as a whole; the drums and everything in the opening sound fine; the weak spot is the struck instrument from about bar 13: metal bars struck with ball-headed mallets, a metallophone or vibraphone, not a wooden marimba; its notes there are quite far off in pitch | investigation M91-1 | M91-1 goal |
| 2026-12-24 | whoops | use the whoops as extracted from the original for now, after hearing how clean the extraction is | three extractions made; no verdict on them yet | `ideas.md` on `m91-t0-instrument-split` |
| 2026-12-24, 13:39 | bars 13 to 20, v3's parts over v2's drum layer | "v3 的乐器配上 v2 的鼓层 还是没有 v2 好" (it scored 103.4% against v2's 102.4%) | v3's mallet and plucked string lose to v2's by ear; no t0 v4 before the user asks | main relay; `t0-v2-vs-v3.md` on `m91-1/t0-v2-vs-v3` |

## Track review page

| Date | Tried | The user's words or verdict | Source |
|---|---|---|---|
| 2026-12-23 | the playback fix of M88 on port 8788 | "很流畅" | main relay, 2026-12-25 |

## Built and not yet heard

As of 2026-12-25. Move a line into a table above when its verdict arrives.

- t1 v3.6 with the slice drums (one low instrument), M93.
- t1 drum hits, original against FM voice, final round, M90.
- t1 v3.6 with the sample drum kit, M95 (its two-bar review page is being built).
- t0 whoops, three extractions, M91.
- t1 v3.5 with the Duet synthesized drums, round 3, M100: four items on the listening queue since 2026-12-25 14:11 UTC, bars 1 to 4, 5 to 12, 13 to 20, 21 to 28 ([t1-duet-drums-r3.md](t1-duet-drums-r3.md)).
- t0 v2 against v3, the other two experiment files, M91-1.

## How the user wants to answer

Decided 2026-12-25, after the process review (branch `m97/process-review`, not landed):

- Answers come as buttons: A, B or same, plus a note.
- A round that fails the automatic checks is still shown to the user.
- A listening session about every half day is fine.
- A listening-queue page is approved. Built 2026-12-25 (M99) in stone-age-track-review: its answers are copied here by `tools/verdicts_settle.py` into a "Listening queue" table. Not yet used by the user.
