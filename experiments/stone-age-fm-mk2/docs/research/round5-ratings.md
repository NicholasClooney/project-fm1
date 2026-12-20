# Round 5 ratings

Summary: round 5 swept the reverb around r4-08 (c11 voice on the c06 anchor). Eight candidates (r5-01 to r5-08) all got 3; the synthetic-anchor candidate r5-09 got 1. The user's comment was "all very similar", with one so-so and the whole round mediocre. The reverb sweep is too subtle to hear, so the 1 to 5 scale has saturated here too. Raw data (gitignored): `scratch/rounds/round5/{results,mapping}.json` (in worktree m29-sweep).

| id | slot | layer | rating | tags |
|---|---|---|---|---|
| r5-01 | A | control, r4-08 repro (rt60 2.5 s, wet 0.9, +6 dB) | 3 | good timbre, good groove, boring, thin |
| r5-02 | E | rt60 6.0 s, wet 1.4, send HPF 300 Hz, +3 dB | 3 | none |
| r5-03 | F | rt60 4.0 s, wet 1.4, send HPF 300 Hz, layer HPF 250 Hz, +3 dB | 3 | none |
| r5-04 | I | rt60 6.0 s, wet 1.4, pre-delay 40 ms, send HPF 300 Hz, layer HPF 250 Hz, +3 dB | 3 | none |
| r5-05 | D | rt60 4.0 s, wet 1.4, layer HPF 250 Hz, +3 dB | 3 | none |
| r5-06 | G | rt60 4.0 s, wet 1.4, +3 dB | 3 | none |
| r5-07 | B | rt60 2.0 s, wet 1.4, layer HPF 250 Hz, +3 dB | 3 | none |
| r5-08 | C | rt60 2.0 s, wet 1.4, +3 dB | 3 | none |
| r5-09 | H | synthetic anchor (FM drums and bass) + best layer (r5-02 settings) | 1 | none |

## User's words

> all very similar

plus: one is so-so, overall mediocre.

## Reading

- The control r5-01 is the r4-08 repro. Round 4 gave r4-08 a 4; here it gets 3, "boring, thin". Same recipe, lower rating: the round's other candidates shifted the reference point, or ratings drift between rounds. Either way, a single rating is not a stable measurement.
- Eight cells that differ in rt60 (2 to 6 s), wet, pre-delay and high-pass settings all land on 3. The differences the sweep finds (ear model 2.01 to 2.12, max pairwise correlation 0.979) are below what the user can tell apart.
- The scale has saturated: with candidates this close, 1 to 5 stops separating them. The only separation is r5-09, the synthetic anchor, which is clearly worse (1). So the FM drums and bass lose to the samples ([synthetic-anchor.md](synthetic-anchor.md)).
- Lesson: more reverb sweeps around r4-08 will not produce a signal. Next rounds need candidates that differ audibly, or a forced-choice design (A/B, ranking) instead of absolute ratings. The ear-model features must also be checked on these tied ratings, where they carry no information.
