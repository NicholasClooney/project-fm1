# t1 drums and percussion, rebuilt as synthesized voices plus a note list

Started 2026-12-24 in Nicholas's Claude Duet project (task "复刻 t1 的鼓和打击乐"). Base: t1 v3.5 (see `../stone-age-music/HANDOVER.md`).
Nothing here has been pushed anywhere.

## State: round 3 (2026-12-24, after Nicholas heard round 2 and said some places are still not quite like the original)

Current files: `t1_drum_kit_r3.json`, `t1_drum_notes_r3.json`, `t1_drums_r3.mid`, `listen/*_r3.mp3`. The round 2 data files were
archived (the renderer changed with round 3); the round 2 listening files are still in `listen/`.
`python3 -I scripts/render_drums.py t1_drum_kit_r3.json t1_drum_notes_r3.json out.wav` rebuilds the whole layer.

What changed against round 2:
- **Bars 5-12 no longer follow the v3.5 recipe for the six kit sounds.** `detect_mid.py` finds slap, tuned drum, conga, the two
  ringing drums and the triplet conga under the pitched parts (correlation with the reference hit in each sound's own band, per
  step, over the four bars that repeat). Bars 13-20 agree with pattern B (bars 23-24) within about 0.5 dB. Bars 5-12 do not:
  a loud tuned-drum hit on step 2 of even bars is missing from pattern B (+7.8 dB, match 0.91), tuned drum odd s14 is +3.5 not
  +7.8, conga even s6 +0.4 not +5.1, conga odd s12 -3.2 not +1.3, slap odd s15 +8.2 not +3.1, slap even s1 +6.3 not +8.2,
  ringing drum B even s7 +4.5 not +0.3 and an extra one on odd s10 (+4.5). v3.5's slices have the same faults; its trims
  tried to make up for them (for example +5.8 dB in 700-1400 Hz on even-bar step 2).
  The hits are now in the notes file as section `bars 5-12 kit`, and the bars 23-24 pieces used for bars 5-12 are cut without
  the six kit sounds. Level at those nine spots against the original (70 ms after the step, own band, with the pitched parts
  in): round 2 between -4.0 and +4.7 dB, round 3 between -1.2 and +1.4 dB.
- Trims: v3.5's table, except 180 Hz-2.8 kHz in bars 9-12 (left untrimmed, because the hits there now sit at found levels).
  Working the trims out afresh (`trim_r3.py`, the drummask.py way) gave +6 dB in the lows at many steps, most likely the
  pitched-part model under-reading the bass, so that table is not used.
- Lows of bars 23-26 (kick and low hand drum) measured again on the original (`refit_low.py`): what is left below 270 Hz
  went from about -5.5 to -7 dB relative. Small.
- `rank.py`: per-step distance in the drum-only bars. Bars 1-4 are closest; bars 21-28 are further off, mostly below 900 Hz.
  Attack rise times and crest factors of original and synthesized hits are alike.
- Score (`tone.py`) does not move: 1-4: 88% | 5-8: 89% | 9-12: 77% | 13-20: 75% | 21-28: 85% | all: 82%.
- Still open: per-hit voices not grouped into instruments; whether the "new" sounds of pattern B really play in bars 5-12
  (only the six kit sounds were checked); left-channel lows of bars 21-28.

## Round 2 (whole track, first version)

(2026-12-24, after Nicholas heard round 1 and said it sounds like the original)

- `t1_drum_kit_r2.json`: 127 voices, parameters only (no audio). Ten kit voices are reused at fixed levels. The other
  117 are single hits measured one by one (B.. = bars 23-24, C.. = bars 25-26, D.. = the highs of bars 7-8). They are
  **not yet grouped into named instruments** (kick is; the C4 drum, A3 drum, clave, second hat and shaker are still
  spread over these per-hit voices).
- `t1_drum_notes_r2.json`: every hit and note of bars 1-4, the highs of bars 7-8 and bars 21-28, the arrangement of
  bars 5-20 and the bars 9-20 trims.
- `scripts/render_drums.py`: renders the whole drum layer from those two files alone (needs only `synth.py` beside it).
  `python3 -I scripts/render_drums.py t1_drum_kit_r2.json t1_drum_notes_r2.json out.wav`
- `t1_drums_r2.mid`: the same hits as a drum MIDI file. The General MIDI note numbers are a rough choice of mine for
  use in a DAW, and bars 5-12 are approximate there (see below).
- `listen/`: `t1_whole_track_synth_drums_r2.mp3` (v3.5 pitched parts + synthesized drums; nothing from the recording),
  `t1_drums_only_synth_r2.mp3`, and `t1_bars_21-24_5-8_13-16_original_then_synth_r2.mp3` (**plays the game's recording**).
  **Files with "original" in the name play the game's recording: keep them out of Git.**

### How round 2 was made

- Bars 21-28: the ten known sounds were found again by correlation (`resid_b.py`; they play 5 to 8 dB louder here) and
  taken out; what was left was measured hit by hit along one 2-bar pattern (`build_b.py`: kick as notes with a pitch
  curve, every other hit as partials plus noise), then each hit was trimmed per band and placed left/right (`build_b2.py`).
  Bars 23-24 stand for 21-24, bars 25-26 for 25-28.
- Bars 5-20 have pitched parts on top, so they were not measured. They follow the v3.5 recipe (`render2.py` in the
  handover), applied to the synthesized bars instead of the recording: per-step pieces of bars 3-4, 23-24, 25-26 and the
  highs of bars 7-8 (`build_d.py`), then the same per-step, per-band trims v3.5 used in bars 9-20 (read off v3.5's own
  drum file against the untrimmed recipe, `asm_full2.py`). **Open: check bars 5-20 against the original with the kit
  voices instead of trusting the recipe.**
- The noise part of a voice interferes with its partials, so a hit's level moved 1-2 dB with the random sequence.
  `synth.synth_noise` now matches every sequence to the calibration sequence per band, and `seeds_a.py` picks, per kit
  voice, the sequence closest to the reference hit. The chosen number is stored as `seed` in the kit file.
- Checks: synthesized layer against the original, per bar and band: within about 1.5 dB in bars 1-4 and 21-28
  (left channel lows of bars 21-28 are 1-3 dB under). Mel distance 3.5 dB (bars 1-4) and 3.4 dB (bars 21-28); the
  original against its own repeat is 0.9 and 1.7 dB.
- Score (handover `tone.py`): v3.5 with slices 1-4: 117% | 5-8: 103% | 9-12: 85% | 13-20: 78% | 21-28: 112% | all: 98%.
  With the synthesized layer: 1-4: 88% | 5-8: 89% | 9-12: 78% | 13-20: 75% | 21-28: 85% | all: 82%.

## Round 1 (bars 1 to 4 only)


- `t1_drum_kit_bars_1-4_r1.json`: ten voices, parameters only. Each voice is a few ringing partials (frequency and level
  against time) plus noise bands (level against time), measured from the cleanest single hit of that sound.
- `t1_drum_notes_bars_1-4_r1.json`: every hit in bars 1 to 4 (voice, bar, step, time, level), and the low hand drum as
  notes with their own pitch and level curves (it is one drum played with pitch bends, each note cut by the next).
- `listen/`: listening files. **Files with "original" in the name play the game's recording: keep them out of Git.**
  `t1_drums_bars_1-4_synth_only_r1.mp3` is synthesized only.
- `scripts/`: the code as it ran (paths are hard-coded to a scratch folder restored with `restore_workdir.sh`).
  `kit.py` measures the voices, `scan.py` finds each sound's other hits, `lf.py` and `build_a.py` do the low drum and the
  event list, `build_a2.py` adds hi-hat and strike noise and compares, `export_a.py` renders stereo and the listening files.
  `sep.py`, `sep2.py`, `gnmf.py` are two separation attempts that were dropped (see below).
  Round 2 order: `seeds_a.py`, `resid_b.py`, `build_b.py`, `build_b2.py`, `build_d.py`, `asm_full2.py` (trim table), `export_json.py`,
  `render_drums.py`, then the handover's `render3.py` and `tone.py`, then `export_r2.py`.
- `from-fm1/`: the FM1 main session's answer of 2026-12-24 with M90's and researcher-2's drum material (text only).

## What was found

- Bars 1 to 4 are one 2-bar pattern played twice. Hits sit on a grid of 105812 samples a bar, each up to about 1 ms off.
- Sounds and where they play (0-based steps; odd bars / even bars):
  low hand drum 0 (slow glide), 3, 7, 9, 11 (plain), 4, 12 (fast swoop up), with a steady 245 Hz tone from step 0 to 4;
  slap 1 and 15 / 1; tuned drum (D4) 14 and a ghost on 2 / 2; conga 6 and a ghost on 12 / 6 and 12;
  a second conga-like drum as a triplet on beats 4.5, 4.67, 4.83 of even bars; ringing drum A on 9 / a three-stroke ruff
  ending 46 ms before step 10; ringing drum B on 7 (soft) and 10 / 7 and 10;
  hi-hat on every step except 1, 5 and 13, at three fixed levels (0, -7.9, -12.2 dB).
- Levels are a few fixed steps per sound (slap two levels 3.2 dB apart, conga two levels 3.3 dB apart), as the FM1
  researcher found: sample playback from a sequencer.
- The hi-hat is not sample-identical hit to hit: waveform match falls smoothly with distance in time. It is matched as an envelope.
- Score (handover `tone.py`, higher is closer, 100% = the original against its own repeat): bars 1-4 with slices 117%,
  FM1 agent's synthesized drums at best 80%, this round 88%. The score does not hear what Nicholas hears.

## Dropped approaches

- Joint least squares on waveforms (one template per sound, gains, sub-sample delays): templates soaked up each other's content.
- Convolutive NMF on the spectrogram with events tied to the grid: better, still mixed sounds that always follow each other.
- What worked: read the pattern off a detailed spectrogram, take each sound from its cleanest hit, find its other hits by
  normalised correlation in its own band, then check the rendered layer against the original band by band and step by step.
