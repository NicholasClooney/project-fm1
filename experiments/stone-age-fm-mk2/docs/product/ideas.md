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
