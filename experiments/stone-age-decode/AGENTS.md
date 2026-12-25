# stone-age-decode agent notes

Decoding the Stone Age Online shortlist tracks into notes, parts and instruments. Repo-wide rules are in the root [AGENTS.md](../../AGENTS.md). Run everything from this folder with relative paths.

- Designers and workers on decode work use Fable 5.2 (`claude-fable-5-2`), spawned with `-- --model claude-fable-5-2`.
- Start with [handover/HANDOVER.md](handover/HANDOVER.md); current state per track is in its table. Read "Mistakes Claude made and corrected" in [handover/RESEARCH_LOG.md](handover/RESEARCH_LOG.md) before trusting a claim in either file.
- This work is independent of `experiments/stone-age-fm` and `stone-age-fm-mk2`: do not read or mix in their research. Comparing the two is the user's decision.
- `experiments/stone-age-track-review` belongs to another task and reads this work's exports; do not edit it.

## Git

- Commit scripts, settings, note lists and t0 analysis JSON directly to Git.
- Use Git LFS for MIDI, `.syx`, `.vced` and the t1 v3.5 simulator bass (`synth_only_t1_fm1_bass_v3_5.flac`), the only permitted audio.
- Keep original tracks, `GAME_AUDIO_*` drum cuts and every mix containing the drum layer local. Never commit `basstgt.pkl`, other pickles, `scratch/` or `work/`. See [docs/technical/git-exclusions.md](docs/technical/git-exclusions.md) before adding files.
- Before every commit run `python3 -I tools/check_git_exclusions.py` and compare `git status` with the game-audio list in the guide. Every full recreation and comparison file holds game audio, because its drum layer is cut from the original.
- `handover/` is the imported bundle, byte for byte except for the work_audio ignore rule. New scripts and docs go beside it, not into it ([decision](docs/decisions/keep-handover-verbatim.md)).

## Running

- Read [docs/technical/restore.md](docs/technical/restore.md) before running a script: they carry hard-coded paths and only work inside a restored working folder under `scratch/`.
- The bundle came from another session. Run its Python with `-I`, never load a pickle from it without checking it first, and read a script before its first run.
- `uv run` fails here until the root workspace is fixed; use the venv described in the restore doc.

## Working with the user's ear

- The tone score does not hear what the user hears. A new version goes to the user as an original-then-recreation comparison; never report a score as proof.
- Score a render with `tools/ear_score.py score` (higher is closer; it needs the bars that play the recording and leaves them out). It is a filter tested on six ear-ranked pairs, not proof; `tone.py` ranks pairs against the ear. Add each new verdict as a pair: [docs/research/score-calibration.md](docs/research/score-calibration.md).
- Before a file goes to the user, run `tools/check_part.py check` on it: pass or fail per part with reasons, among them every missing or extra hit with bar and step. A failed round is still shown to the user, with the list. A pass is not proof: [docs/research/part-check-results.md](docs/research/part-check-results.md).
- Build parts, then instruments, then the scoring loop. Never ship an automatic resynthesis as a version.
- Listening order per track: the instrument list, then single hits or notes, then one part, then the whole track. Do not build a later step before the earlier one has a verdict.
- Each listening file changes one thing and asks one question, with a default that applies if no answer comes.
- Put every listening question in the queue with `tools/queue_add.py` in [stone-age-track-review](../stone-age-track-review/README.md#listening-queue), and read the answer from its `scratch/verdicts.jsonl`.
- At most two rounds on one sound without the user listening. Then work on something else.
- Work that is done and waiting to be heard has mission status `needs-decision`, not `ready-to-push`.
- Write every verdict into [docs/research/ear-verdicts.md](docs/research/ear-verdicts.md) the same day, in the user's own words, with its source.
- Record every idea the user raises in [docs/product/ideas.md](docs/product/ideas.md).
