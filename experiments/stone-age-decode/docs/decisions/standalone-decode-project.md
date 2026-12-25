# A standalone public project for decoding music

Decided with the user on 2026-12-25 (mission M101). The build plan is in [../product/standalone-decode-plan.md](../product/standalone-decode-plan.md).

**Summary**

- The decode work becomes its own public repository, working name `decode`. A person with an AI agent puts in a track and gets back the notes, the instrument list and a sound per instrument.
- A track is **done when it is close**, not when it is identical: the automatic checks pass, the ear says "close" once, and the exports exist.
- v1 handles short instrumental music. Songs with vocals are the first experiment after v1.
- Stone Age work stops now and comes back later as a use of the finished tool.

## The user's words

"A polished project we can release to the world, a workflow that works really well so people can put a track of music into it and say decode and reverse engineer, and then get all the sounds, all the instruments, all the notes."

## Decisions

| # | Question | Decision |
|---|---|---|
| 1 | What "done" means for a track | Close is done: `check` passes (or its failures are listed and accepted), one ear verdict "close" on the full mix, and the exports are written. Nobody chases the last 5%. |
| 2 | Who it is for | A person running an AI coding agent on their own machine. The agent does the work; the person listens and presses buttons. A one-command, no-agent mode is not a v1 goal. |
| 3 | Music in v1 | Short instrumental tracks: no vocals, about ten instruments or fewer, a few minutes at most (game music, small electronic pieces). |
| 4 | After v1 | Songs with vocals, as an experiment: split off the vocal with an open tool, keep it as an audio stem plus a melody line, decode the rest. The user wants to try this; it is not promised in v1. |
| 5 | Where it lives | A new public repository under `~/Source/Projects`, created with the `new-project-setup` skill. Only generic code moves. Nothing with game audio in its history. |
| 6 | Output per track | A MIDI file, an instrument list, per instrument a sound-parameter file (JSON, playable by the project's own small synth or sampler) and a rendered stem (WAV), plus the full rebuilt mix. Any DAW can use it; no FM1 needed. |
| 7 | Drums | Two modes. Default: the pattern is rebuilt as notes and played on the closest free samples, passing on "close". Optional local preview: slices cut from the user's own recording, with file names that say the file holds the original recording. |
| 8 | Showcase | A track whose licence lets both the original and the rebuild be published. The first build task has an agent find three CC0 or CC-BY candidates and the user picks one by ear. |
| 9 | t1 v3.5 and t0 v2 | A written case study with notes, instrument lists and parameters. Their audio stays local: both use slices of the game recording as drums. |
| 10 | Stone Age work | Paused. No more rounds on t1 drums, the t0 metallophone or the eight other tracks until the tool has taken the showcase track to done. Then t1 and t0 are run through it as the second and third real tracks. |
| 11 | Name | `decode` as a working name. The real name is chosen before the repository is created. |

## What the project does not do (v1)

- Promise an identical copy, or the original's exact samples.
- Run fully automatically without a person listening.
- Handle vocals, large ensembles, live recordings or long songs.
- Synthesize drums with FM.
- Export FM1 voices. That stays in `project-fm1` as an add-on that reads the public project's output.
- Ship or host any recording. The user brings their own audio and is responsible for what they publish.
- Depend on tmux-agents or on one agent product.

## Why

- Three days of rounds stood near "95% alike" because the goal was "identical" and the drums of the original come from a sample library nobody can name. FM voices and free samples reach close, not identical. A goal that can be met ends the loop.
- The fastest stretch was one person talking to one agent with short files to judge (the process review on branch `m97/process-review`; what was decided from it is in [ear-verdicts.md](../research/ear-verdicts.md#how-the-user-wants-to-answer)). The product is that loop, made repeatable: fixed listening order, one question per file, verdict buttons, checks before the ear.
- No score has earned the right to replace the ear ([score-calibration.md](../research/score-calibration.md)). So the listening queue is the core of the tool and the checks are filters.
- A public repository must not carry game audio or depend on private tooling. Hence a fresh repository, file-based verdicts with a Copy all fallback, and agent-neutral instructions.

## Open tools and their licences

Checked by web search on 2026-12-25. This is a first reading. Before a tool is adopted, the build mission reads its licence file itself and records the result in the new repository. Tools are installed by the user as dependencies; the project does not redistribute model weights.

| Tool | Job | Licence as found | Note |
|---|---|---|---|
| Demucs (htdemucs) | split a mix into stems (drums, bass, other, vocals) | code MIT; repository archived 2025-01-01 | the licence of the pretrained weights is disputed (trained on MUSDB, "research purposes"). Optional step only, downloaded by the user, never bundled. Look for a maintained alternative. |
| Basic Pitch (Spotify) | audio to MIDI, pitched instruments | Apache 2.0, code and model | first candidate for a note draft |
| ADTLib | drum transcription | BSD | old; test before relying on it. Our own hit detector (`ear_score._band_hits`) is the fallback |
| MT3, YourMT3 | multi-instrument transcription | not established | do not adopt until the licence is read |
| librosa, numpy, scipy | analysis | not checked here | check when added |

An open tool gives a draft. Our evidence says a draft is never a version: t0 v1 was an automatic resynthesis and the user called it terrible. The agent corrects the draft part by part, and the ear decides.

## What moves to the new repository

| From | What | How |
|---|---|---|
| `tools/ear_score.py`, `tools/check_part.py`, their tests | scorer and check list per part | move; replace the hard-coded t0 and t1 tables with a per-track config (bars, grid, parts, bars that play the recording) |
| `calibration/pairs.json`, `calibration/parts.json` | the format | move the format; the Stone Age entries stay here and become the case study's data |
| `experiments/stone-age-track-review` (`site/`, `tools/build_data.py`, tests) | review page: timeline, On and Solo, timed notes | move, with the track names made generic |
| branch `m99/listening-queue` | queue page, verdict server, entrance marks, file formats | land it here first, then move. `--notify-from` (tmux-agents) stays optional and off by default |
| `AGENTS.md`, "Working with the user's ear" | listening order, one change per file, two unheard rounds at most | rewrite as the new project's agent guide, agent-neutral |
| `docs/research/score-calibration.md`, `part-check-results.md`, the process review | method and limits | rewrite as method docs without game audio paths |
| `handover/scripts/` | renderer, voice fitting, onset and note tools (about 100 one-off scripts) | do not move as they are. Rewrite the few that the pipeline needs, each with tests, when its step is built |

Stays in `project-fm1`: `handover/` as imported, the FM1 bass voice work (`t1_bass_from_syx.py`, `.syx`, `.vced`), everything that names a Stone Age file, the restore docs and the Git exclusion check.

## What this replaces

The row "Rebuild the drums as notes ... needed before any recreation can be published" in [ideas.md](../product/ideas.md) is now answered by decision 7. "Never ship an automatic resynthesis as a version" in [AGENTS.md](../../AGENTS.md) still holds and moves to the new project.
