# Symbolic music model

Researched 2026-12-18. Status: open.

**Summary:** Can an open symbolic model continue transcribed StoneAge MIDI in the same style? The Anticipatory Music Transformer (AMT) can, but only some seeds are usable: 2 of 4 continuations matched the reference note density, 2 degenerated. `engine.py --style model --midi FILE` plays the result. Not yet judged by ear.

**Question:** Get original, style-matched multi-track material without hand-writing rules.

**Constraints:** Open licence, local, no signup, Mac (MPS or CPU), no generated MIDI or weights in Git.

**Assumptions:** Basic Pitch transcriptions of Demucs stems are accurate enough as a prompt. BPM is 100 for both tracks (not checked for b0).

**Findings:**
- Model: `stanford-crfm/music-medium-800k` (Apache-2.0, ungated, `anticipation` package from GitHub). Not compared with a second model; no other model was tried.
- Prompts: Basic Pitch on the `other` and `bass` Demucs stems of `sabgm_t1` and `sabgm_b0` (no M21 output existed), merged as programs 80 and 33, first 12 s used. Reproduce with `tools/amt_generate.py` in a venv with torch, transformers, mido and anticipation.
- Speed (M-series, MPS): 6 s of continuation about 90 s; 33 s of continuation 96 s for a sparse seed. A stalled-looking 12-minute run was the first one; seeds differ widely.
- Statistics of the continuation (onsets per second; profile town 6.8, battle 5.5): t1 seed 1 5.9 (good), t1 seed 2 64 (note spam), b0 seed 1 5.5 (good), b0 seed 2 0.03 (collapsed to one pitch).
- Originality: `tools/check_originality.py` (4-bar rhythm or contour match against the prompt and stem transcriptions, prompt bars skipped) found no copies in any of the four.
- Rendered on the Mac emulator: `scratch/m22out/wav/{t1,b0}_gen{1,2}.wav`, pitch below 50 is bass.

**Conclusion:** Usable as a source of originals if each seed is filtered by density first. Not heard yet, so quality is unknown. Use seeds 1 for both tracks as the candidates.

**Outcome:** idea logged in [ideas.md](../product/ideas.md). Open: listen, add a density filter to the generate script, try a second model, tune the lead and bass voices.
