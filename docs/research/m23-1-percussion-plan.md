# M23-1 opening percussion: research plan

Re-study how the opening percussion of `sabgm_t0.wav` (first ~9 s) is made, starting with the first clearly audible hit. Summary: find out whether the track plays repeated PCM samples, isolate a clean single hit, resynthesize it as an independent parametric instrument, and judge it by blind listening instead of one score.

## Independent judgment

- The overnight search optimised a metric and got worse by ear (G beats the latest version on bass, drums, pluck and accompaniment before the flute). So the metric is suspect, not just the parameters. Phase 4 audits it first.
- The source is a 22.05 kHz 8-bit stereo WAV, so it is likely sample-based (tracker-like). Hypothesis H1: each hit is one PCM sample replayed with pitch, volume and envelope changes. All instrument labels (kick, tom, conga...) stay hypotheses until verified.
- If H1 holds, the cleanest hit may be a single un-overlapped onset, or the same sample found in another of the 25 tracks.

## Ground rules

- Frozen: `scratch/marinas-lab/baseline-G/` and both night archives are read-only. Never overwrite or resume the night run.
- Source: `scratch/marinas-lab/bgm80/sabgm_t0.wav`, verified byte-identical (shasum b640df49...) to the client original `projects-stone-age/client/assets/legacy/sabgm_t0.wav`; `scratch/music/` does not exist (SOURCE.json has the file list; `scratch/stoneage/sabgm_t0.wav` is a different file, do not use) `scratch/marinas-lab/SOURCE.json`); other tracks in `scratch/marinas-lab/bgm80/` and `bgm25/`, stems in `scratch/stems/`.
- Audio, stems, transcriptions, plots stay out of git (under `scratch/m23-1/` outputs). Only code and reports are committed.
- FM1 hardware stays off. No sample playback, spectral reconstruction, per-frame memory or residual replay in the final synth. Extraction is allowed in analysis only, and every file is labelled `extracted`, `separated`, or `synthesized`.
- Output root: `scratch/m23-1-out/` (git-ignored), listening index at `scratch/m23-1-out/LISTEN.md`.

Code lives in the package `tools/m23_1/` (run as `python -m tools.m23_1.<part>...`, like `tools.marinas`).

## Parts (one worker, one worktree each; B merged into A)

| Part | Phase | Owns | Deliverable |
| --- | --- | --- | --- |
| A analysis | 1, P0/P1 | `tools/m23_1/analysis/`, `docs/research/m23-1-source-analysis.md` | HPSS, NMF, transient detection, onset cross-correlation, multi-resolution spectra on the first 9 s; answers the six questions; cross-track search of 25 tracks for the same sample; best clean single hit |
| B listening | 2 | `tools/m23_1/listen/` | merged into A's worker (B only depends on A's separation): labelled WAVs: opening, percussion, bass, candidate voices, single hit, repeated hits, residual; waveform, spectrogram, decay-track plots |
| C audit | 4 (first half) | `tools/m23_1/audit/`, `docs/research/m23-1-g-vs-latest.md` | G vs latest param diff, group-wise rollback and ablation, scorer vs ear check, loudness/transient/mix bias. Independent of A, starts now |
| D synth | 3, P2 | `tools/m23_1/synth/` | several competing models (modal, additive, FM, noise+resonators, hybrid), fit to A's reference hit, multiple audibly different versions each. Starts after A's reference hit |
| E blind page | 4 (second half) | `tools/m23_1/blind/` | local page: reference always playable, A/B/C/D switch at the same position, loop a short segment, loudness matching, rating and ranking saved to JSON. Starts now with placeholder audio |

Phase 5 (velocity, pitch, new rhythms, other tracks) follows once D has a candidate; P3 and P4 are not started.

## Holds

Anything that needs the user's ears (judging candidates) waits until E's page works and the files are loudness matched. Until then, work is measured and logged only. No success claims from a score.

## Housekeeping

- Record the idea in `docs/product/ideas.md` (status: active).
- Each part writes a short report in `docs/research/` with an entry in `docs/research/README.md`. Feat/fix commits add changelog notes per repo rules.
- Reviewer before landing; land with `--ff-only` after main's approval.
