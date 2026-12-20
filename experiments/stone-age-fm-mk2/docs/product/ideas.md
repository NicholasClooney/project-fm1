# Ideas

| Idea | Status | Outcome |
|---|---|---|
| Blind review page with instant switching and original reference | done | `review/` |
| Ear model calibrated from the user's first 1-5 ratings | open | round 0 collects the ratings |
| Round-aware review page (`--round N`, one data dir and result set per round) | done | `uv run python -m review --round 1` |
| Review page A/B button and high-band-only (1 kHz high-pass) toggle | done | `review/` |
| FM needs its own drum answer: every "good groove" candidate uses V7 sampled drums | open | from [round 0](../research/round0-ratings.md) |
| Fix notes before timbre: "wrong notes" is on most low scores | open | from round 0 |
| Anchor-based rounds: every candidate is c06 with only the layer under test changed | open | rule from [round 1](../research/round1-ratings.md), for round 2+ |
| Drop near-duplicate candidates (correlation above about 0.98) and space parameters far apart | open | rule for round 2+ |
| FM layer built from transcribed notes of the original stem (Demucs + basic-pitch), compared with the V7 MIDI version | open | rule for round 2+ |
| Scripted note clean-up (snap onsets, drop octave/twelfth duplicates, velocity threshold) before synthesis, no hand editing | tried | [note-cleanup.md](../technical/note-cleanup.md): small gain on t0 (extras 18 to 15); round 3 compares it by ear |
| More and better reverb, less mud (c11 voice is right): sweep rt60, wet, pre-delay, high-pass on send and layer, gain | tried | user: "两个还行 但是差混响"; [reverb-sweep.md](../technical/reverb-sweep.md), round 5 pending ratings |
| Search the voice under the r4-08 reverb (render through the reverb inside the loss), seeded from the top 20 of the dry search | tried | M29: [reverb-voice-search.md](../technical/reverb-voice-search.md); loss 1.4517 to 1.1824, ear best 1.70 vs control 1.90, no round built |
| Degradation dataset on tagged damage (wrong notes, muddy, harsh, thin, dry, level, timing) with per-axis distance heads; stereo at native rate with width and pan axes | tried | M30 A: [degradation-dataset.md](../technical/degradation-dataset.md); heads separate axes on unseen seeds (0.995), transfer across sources is weak, anchor is still mono |
| Per-axis scores (notes, timbre, space, level) and a Pareto layer search instead of one loss; candidates that differ on one axis by a clear step | tried | M30 part C: [per-axis-scores.md](../technical/per-axis-scores.md) |
| Stereo: measure side energy and L/R correlation of the stem, render the layer with pan and a stereo reverb, score it in the space axis | tried | M30 part C, same doc |
| Seed the search from FM1 factory presets (Piano 4/7, electric piano, vibraphone, harp) and c11 | tried | the 128-voice V15 factory bank decoded from fm1_open (approved read-only), seeds both searches; see per-axis-scores.md |
| Fit the dry voice first (partials 2, 3, 4, 6, 8 over time) and validate on held-out phrases of the 19.59 s window | tried | `axes/dryfit.py`: 13.8 to 7.2 dB on train pitches, 6.9 on held-out pitches; held-out windows scored; the fitted voice is far from the stem (timbre 7.8 dB) |
| Notes axis: check Dry octave ambiguity (53/65, 55/67); V7 Hands and Low are triggers, not pitches | tried | octave-tolerant F1 reported; triggers are not scored |
| Timbre targets from averaged single notes instead of the Demucs stem | done | [timbre-targets.md](../technical/timbre-targets.md): 34 pitches built, 8 graded good; not yet listened to, and the search loss does not use them yet |
| Phone pairwise review: two 3 s clips vs the original, A / B / same, pairs chosen by a Bradley-Terry fit, anchors of known damage in the pool | tried | M30 part D: [pairwise-review.md](../technical/pairwise-review.md); needs the user's 50 pairs |
