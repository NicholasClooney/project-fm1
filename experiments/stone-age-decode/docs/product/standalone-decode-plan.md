# Plan: the standalone decode project

How to build the public project decided in [../decisions/standalone-decode-project.md](../decisions/standalone-decode-project.md). Written 2026-12-25 for mission M101. Nothing here is built yet.

**Summary**

- One track goes through six stages. Each stage ends with a short listening session, and the next is not built before the verdict.
- Five missions take it from an empty repository to a published showcase track. The first three produce something the user can use.
- The user's time per track is the measure of success: target under one hour of listening for a one-minute track.

## What a person does

1. Clone the repository and open it with their agent.
2. Put a track in `tracks/<name>/original.wav` (WAV, FLAC, MP3 or M4A; converted on import) and say "decode this".
3. Open the queue page on their computer or phone when the agent says items are waiting. Each item has a question, players and buttons (A, B, same, plus a note).
4. Receive the result in `tracks/<name>/export/`.

The agent reads `AGENTS.md` and follows the stages below. Any agent that can run commands and read files can do it. Verdicts are lines in a file; the page's Copy all is the fallback when no server runs.

## Stages for one track

| Stage | The agent does | The person decides | Check before the ear |
|---|---|---|---|
| 0. Import | convert, find tempo and bar grid, cut the track into sections, find repeats | whether the grid and loop are right (one click track over the original) | grid drift over the whole track |
| 1. Instrument list | mark each place a new sound enters (agent first), draft names | per mark: new, same as an earlier one, or not new; a name | none |
| 2. Notes draft | optional stem split, automatic transcription, then correction per part against the recording | nothing yet | `notes` and `hits` per part |
| 3. Single sounds | per instrument: fit a sound (synth parameters or the closest free sample), one note or hit | per instrument: original then ours, close or not | `partials`, `decay` |
| 4. Parts | each part over the accepted base, one change per file | per part: A, B or same | `hits`, `timing`, `decay`, `level`, `stereo` |
| 5. Full mix | render the mix, write the exports | "close" or what is still off | all checks; `ear_score` against the last accepted version |

Rules carried over from the Stone Age work: one change and one question per file, with a default; at most two unheard rounds on one sound; a failed check is still shown, with its list; every verdict lands in the track's verdict file the same day.

## Files for one track

```
tracks/<name>/
  original.wav            local, gitignored by default
  track.json              tempo, grid, sections, repeats, bars that play the recording
  instruments.json        the instrument list, with each entrance
  notes/<instrument>.json notes per instrument
  sounds/<instrument>.json synth parameters, or a sample reference with its licence
  queue.jsonl             listening items
  verdicts.jsonl          every answer, appended
  export/
    <name>.mid            one track per instrument
    instruments.md        the list, readable
    sounds/               the parameter files
    stems/<instrument>.wav
    mix.wav
    mix-local-preview-contains-original.wav   only in the drum-slice mode
    REPORT.md             checks, verdicts, what is close and what is not
```

`.gitignore` excludes audio by default. A showcase track is opted in on purpose, with its licence beside it.

## Sounds

- A small built-in synth (the renderer of the t1 work, rewritten: additive and simple FM voices, two beating voices, slides, envelopes) plays `sounds/*.json`.
- A sampler plays one-shot samples for drums and for instruments the synth cannot reach.
- A free sample set with a recorded licence per pack is the drum default. The agent picks the closest sample per drum by the `partials` and `decay` checks, then the ear confirms.
- The report says per instrument how it was made and how close the ear judged it.

## Missions

Each mission ends with something the user can try. Sizes: S is hours, M is about a day of agent work.

| # | Mission | Delivers | Size | Needs the user |
|---|---|---|---|---|
| 1 | Repository and spine | new repository (`new-project-setup`), name chosen, `AGENTS.md`, track folder layout, import stage, the review page and listening queue moved over and made generic, verdict file. Lands `m99/listening-queue` in `project-fm1` first. Three CC0 or CC-BY showcase candidates on the queue | M | pick the name; pick the showcase track |
| 2 | Checks and scorer | `check_part.py` and `ear_score.py` moved, driven by `track.json`, tests passing without any game audio (synthetic fixtures) | M | nothing |
| 3 | Notes and instrument list | stages 1 and 2 on the showcase track: entrance marks, licence review of the transcription tools written down, draft plus correction, MIDI export | M | confirm the entrance marks; one listen of the notes on plain sounds |
| 4 | Sounds and drums | stages 3 and 4: built-in synth and sampler, sound fitting, free drum samples with licences, the local slice preview | M to L | single sounds, then parts |
| 5 | Showcase and release | stage 5 on the showcase track, exports, README with the before and after, the Stone Age case study (text and notes only), first release | M | the "close" verdict; read the README |

After v1, in this order unless the user changes it:

1. t1 and t0 through the tool, finished as "close" with free-sample drums.
2. The vocal experiment: one song, vocal split off and kept as a stem.
3. The FM1 voice export as an add-on in `project-fm1`.
4. The eight other Stone Age tracks.

## Risks

- **Transcription drafts are poor on dense music.** Kept small by the v1 scope and by agent correction per part. If the draft costs more than it saves on the showcase track, mission 3 says so and the tool starts from our own onset and pitch tools.
- **The checks were tuned on ten versions of two tracks.** They may be wrong on other music. They stay filters; mission 2 keeps the calibration command so a new track's verdicts retune them.
- **"Close" could drift back to "identical".** The report records the verdict and the track is closed. Reopening it is a new decision by the user.
- **Free samples may not come close for unusual drums.** The report then says "closest free sample" for that instrument. That is an accepted result, not a blocker.
- **Licences.** Stem and transcription weights are the weak point (see the decision doc). Every such tool is optional and installed by the user.

## Not decided yet

- The project's real name (before mission 1 creates the repository).
- The showcase track (during mission 1, by ear).
- The licence of the project's own code. Proposal: MIT, asked at mission 1.
