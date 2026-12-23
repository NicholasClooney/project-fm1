# Stone Age Online music decoding: handover

Written 2026-12-23, about 16:45 London time, when Nicholas stopped the work in Claude Duet to continue
it in Claude Code sessions in the FM1 project. This file is the starting point. `RESEARCH_LOG.md` is
the full record (his listening feedback per version, what the data showed, mistakes, scores).

## The goal and his ground rules

- Turn the music of the old game Stone Age Online into MIDI-style music: notes, separate parts, the
  right instrument per part. Ten shortlisted tracks: `sabgm_s1, b0, b1, t0, t1, f0, f1, d0, d1, d2`.
- He asked for a fresh approach: the existing research folders of project-fm1 were **not opened**.
  Only `lib/fm1-core` (the FM1 / DX7 simulator) was used, on his word "Use the simulator". Whether
  to compare with the older research now is his decision.
- He judges by ear. Every version went back to him with an original-then-recreation comparison file.
- He wants, later, the research notes, scripts and workflow for his repository, a blog post and
  social posts. Nothing has been pushed or published anywhere.
- The FM1 voice files (`.syx`) were never tried on the real FM1. The simulator's README mentions
  SysEx safety limits documented elsewhere in the repository; nobody here read them. Sending a voice
  to the hardware is his call.

## Where each track stands

| Track | State |
|---|---|
| t1 | **v3.5, confirmed by his ear as the base.** Tone score 98%. |
| t0 | **v2, built the t1 way, not yet judged in detail.** He heard something vocal-like in it and asked where it comes from; that is unresolved (see below). |
| f0 | Not started. Next in the ranking (15 of t1's drum sounds match, same bar length as t1). |
| d1, f1, b0 | Not started. Some of t1's drum sounds (7, 7, 5). |
| s1, b1, d0, d2 | Not started. No match with t1's drum sounds. |

The ranking method and its weak spots are in `RESEARCH_LOG.md`, "Which other tracks share t1's instruments".

## What is rebuilt and what is reused from the recording

This matters for honesty and for git.

- **Drums and percussion are never synthesized.** In both tracks they are slices of the original
  recording's percussion-only bars, laid under the whole track.
  - t1: drum-only bars 1 to 4 and 21 to 28, plus per-step trims; in bars 5 to 12 the percussion above
    about 1 kHz is also taken from the original.
  - t0: original bars 1 to 4 under bars 1 to 20; original bars 21 to 24 under bars 21 to 28; in bars
    13 to 20 everything above 3 kHz comes from original bars 21 to 24; bar 29 is original bar 1.
- **Every pitched part is recomposed:** notes written or fitted, played on instruments built here
  (additive synths in `sl.py` and `t0lib.py`, and the FM1 simulator for t1's bar-start bass notes).
- So sections that are percussion only score about 100% or more **by construction**. Only the
  sections with pitched parts say anything.
- The drum parts have no real note list yet (t1's MIDI has drum notes named after the slices; t0's has none).

## The workflow as it actually ran for t1

1. **Measure the grid.** Bar length by autocorrelation (`tempo.py`), swing from onset times
   (`swing.py`). t1: bar = 105808 samples at 44.1 kHz, 100.03 BPM, 28 bars, off-16ths at +0.30 and +0.80 beat.
2. **Find the percussion-only bars** and build the drum layer from them (`render2.py`, `drummask.py`).
3. **Transcribe each pitched part** by narrow-band tracking of single overtones (`demod.py`, `bp.py`,
   `harm.py`, `bassdecay.py`), always against the same place in a percussion-only bar. Notes are
   written by hand in `gen_t1.py`, which writes the MIDI.
4. **Identify each instrument from single notes:** overtone levels per pitch, attack, fade rate,
   vibrato or beating, pitch slides (`abs.py`, `keyfit.py`, `leadfix.py`, `strike.py`).
5. **Fit, do not guess.** Per-note loudness and a few tone settings are fitted against the original's
   mel spectrogram (`fit3.py`, `fit4.py`); the FM1 bass voice by search on the simulator (`fmbass.py`,
   `fmbass2.py`, `fmpitch.py`).
6. **Score** (`tone.py`, `cmp.py`), render (`render3.py`), export a comparison file, and **ask his ear**.
7. **Take his note to the data.** Each time he named a second or a sound, the data confirmed something
   real that the score had not shown: the pan flute is two voices beating, the long low G is one
   smooth keyboard-like note, the bass run belongs to that keyboard-like instrument and each note
   snaps up into pitch. The table "What his ear caught and what the data then showed" in the log has all of them.

Versions v1 to v3.5 and the script used for each step: `RESEARCH_LOG.md`, "How each version was built".

## The scoring loop, and how far to trust it

- `tone.py <render.wav>` (t1) and `tone2.py` / `t0lib.score()` (any track): mean absolute log-mel
  difference between original and recreation, per section. 100% = the original against its own
  repeated bars, 0% = the original against the other nine tracks. Needs all ten original WAVs.
- `cmp.py original.wav render.wav`: per-section spectrum, envelope and chroma (note match) figures.
- `t0fit.py <section> '<json list of [setting, [values]]>' [rounds]`: tries one setting at a time
  and keeps what raises the section's score. `t0fitnotes.py`: non-negative fit of every candidate
  note's loudness.
- **Limits learned the hard way:**
  - The score does not hear what he hears. t0's automatic first version, which he called terrible,
    scores about 80% on this scale. t1's score stayed at 98% through three fixes he clearly heard and confirmed.
  - Left free, the loop bends an instrument's tone to imitate sounds that are missing (it made t0's
    marimba 10 dB too bright with a ring three times too long). **Hold each instrument's tone to what
    single notes measure, and let the loop set only loudness and echo.**
  - Never ship an automatic resynthesis as a version. Parts, then instruments, then the loop.

## t0 v2 in detail (unfinished)

Constants: bar = 107980 samples, 98.02 BPM, 29 bars, same swing as t1. Bars 1 to 4 drums only;
A = bars 5 to 12, B = 13 to 20, C = 21 to 28 (bars 21 to 24 percussion only).

- **Lead, bars 5 to 12 (92%):** 16 notes written by hand in `t0notes.py`. One flute-like voice whose
  2nd overtone is loudest, +4 cents, vibrato 4.8 Hz of +-30 cents starting 0.58 s into a note.
  It is **not** t1's pan flute. This pure tone with late vibrato is the likeliest thing to sound like
  a voice; he asked where "the vocal" comes from and nobody has checked which sound he means.
- **Marimba-like instrument, bars 12 to 20 (77%):** partials 1, 2 (-19 dB), 4.02 (-23), 7.03 (-21),
  10.1 (-27), fade about 20 dB/s, attack 12 ms. 293 notes of -18 dB and louder, loudness fitted.
  Only about 53 are loud melody notes. The rest are quiet and partly stand in for sounds not yet
  identified (regular per-bar hits around E6/B6, Eb6, F6, C#5 look like extra percussion). The notes
  at MIDI 87 and above are on a separate "bell" part that uses the same voice.
- **Bars 25 to 28:** a soft line Eb6 (pulsing about 4 times a second) C6 G5 F5 E5 C5, fitted on the
  marimba voice. The pulse fits t1's two-voice pan flute, so the instrument is probably wrong.
- **Bar 12, beat 3:** a soft bright C chord, approximated with four hand-set notes.
- **Not done:** identify the quiet detail in bars 13 to 20, the right instrument for bars 25 to 28,
  stereo position of the lead, a drum note list, his ear on any of it.

How `notes_B.json` came about (not one command): `onsets.py` over bars 13 to 20 -> `cand_B2.json`
(669 starts) -> `t0fitnotes.py ... -22` -> `notes_B_all.json` (459 notes) -> kept those of -18 dB
and louder and added the bar-12 chord by hand -> `notes_B.json`. `notes_C.json`: hits in bars 25 to
28 that bars 21 to 24 do not have (`cand_C.json`) -> `t0fitnotes.py ... -20`.

## Running it

Needs Python 3 with numpy, scipy, librosa, soundfile, mido, matplotlib; ffmpeg; a C++ compiler for
the simulator. The scripts carry hard-coded paths (`/home/user/sa` and `/mnt/project-files/stone-age-music`),
so use the restore script, which copies them and rewrites both prefixes:

    sh restore_workdir.sh <new working folder> <folder with the ten original sabgm_*.wav> <project-fm1>/lib/fm1-core

It was tested once on Linux in a clean folder: t0 v2 re-scored to the same figures and t1 v3.5
re-rendered sample for sample. On a Mac the simulator should build itself through its own
`build.sh` on first use; that path was not tested here. Then, from the working folder:

    # t0 v2: render and score (use "-" in place of the prefix to score without writing files)
    python3 -I scripts/t0try.py out/t0/t0_v2
    python3 -I scripts/t0fit.py 5-12 '[["lead_gain",[-3,-2,-1,0,1]],["lead_send",[0.1,0.2,0.3,0.4]]]' 2
    python3 -I scripts/t0export.py out/t0/t0_v2 v2          # mp3s, MIDI, review files into export/

    # t1 v3.5: render, score, export
    python3 -I scripts/render3.py out/v/t1_notes13.mid out/v/drums4.wav out/v/v35.json out/v/t1_v35.wav '{"bass_wav":"out/v/fmb_v35.wav","stems":true}'
    python3 -I scripts/tone.py out/v/t1_v35.wav
    python3 -I scripts/cmp.py audio/sabgm_t1.wav out/v/t1_v35.wav
    python3 -I scripts/export_version.py v3_5 out/v/t1_v35 out/v/t1_notes13.mid out/v/v35.json 13

Not re-verified, from the notes of the day: t1's notes come from `gen_t1.py <out.mid>`; the low
keyboard tables from `keyriff.py <old fit.json> <old mid> <new mid> <out fit.json>`; the FM1 bass
from `fmbass_render.py <voice.json> <mid> <fit.json> <ref_bass_stem.wav> <out.wav> 0 small scooponly`
(the reference stem is an earlier render's bass stem, which is not in this handover; the finished
bass render is, in `work_audio/`). t0's bars 1 to 20 drum layer came from
`MINL=-44 REVERB=0.12 autobuild.py t0 107980 29 1,2,3,4 out/t0 b2`; the finished layer is in `work_audio/` too.

Many scripts in `scripts/` are one-off measurements from the day and are kept as a record, not as tools.

## What each folder is

- `RESEARCH_LOG.md`: the record. Read "Mistakes Claude made and corrected" before trusting any claim.
- `scripts/`: every script, unchanged.
- `settings/`: fitted settings per stage for t1 (`v35.json` is current; `fm_bass2_4.json`,
  `fm_pitch.json` and the `.vced` files are the FM1 bass voice), survey results, and `settings/t0/`
  (`P.json` instrument settings, `notes_B.json`, `notes_C.json`, candidates and detected note starts).
- `midi/`: the note files the t1 renders were made from (`t1_notes13.mid` is current).
  `midi/delivered/`: every MIDI file and FM1 voice file he was given.
- `notes/`: the note lists exported for the review page (per part: start, length, pitch, loudness; bar starts).
- `work_audio/`: three working audio files the renders read. Two are game audio (see below).
- `restore_workdir.sh`: rebuilds a working folder from all of the above.

## Files that contain the game's original audio (keep out of git)

project-fm1 is public, so these must not be committed or published.

In this zip:
- `work_audio/GAME_AUDIO_t1_drum_layer_drums4.flac`
- `work_audio/GAME_AUDIO_t0_drum_layer_bars_1-20.flac`

Both are ignored by `work_audio/.gitignore`. Nothing else in the zip holds audio.
(`work_audio/synth_only_t1_fm1_bass_v3_5.flac` is simulator output; `settings/basstgt.pkl` and the
JSON files are measurements, not audio.)

Not in this zip, in the Claude Duet project folder `stone-age-music/` (and whatever a restored
working folder writes to `audio/`, `out/` and `export/`):
- The ten original tracks themselves (`sabgm_*.wav`).
- **Every full recreation**, because its drum layer is cut from the original:
  `t1/sabgm_t1_recreation*.mp3`, `t0/sabgm_t0_recreation_v1.mp3`, `t0/sabgm_t0_recreation_v2.mp3`.
- **Every comparison file** (original, then recreation): `t1/sabgm_t1_original_vs_*.mp3`,
  `t0/sabgm_t0_original_vs_recreation_v1.mp3`, `t0/sabgm_t0_original_vs_recreation_v2.mp3`.
- In `review/` and its version folders (`v3_4/`, `v3_5/`, `t0_v1/`, `t0_v2/`): `*_original.mp3`,
  `*_drums.mp3` and `*_full_mix.mp3`. The track review page built in a separate task plays these files.

Synthesized only, no game audio, as far as they were built here: the single-part files
(`*_alone_*.mp3`, `sabgm_t1_rebuilt_instruments_only_*.mp3`), the other part stems in `review/`,
all `.mid` and `.syx` files. One caveat: the part stems in `review/t0_v1/` are an automatic
resynthesis of the original's own spectral peaks, so treat them as derived from the recording.
