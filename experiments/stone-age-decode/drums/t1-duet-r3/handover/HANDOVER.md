# t1 drums and percussion, synthesized: handover to the FM1 project (2026-12-24)

From Nicholas's Claude Duet task "复刻 t1 的鼓和打击乐". Nicholas asked for it to be sent to the FM1 project and said he will
review it later. Nothing was committed or pushed from the Duet side.

**This bundle holds no game audio.** The comparison files that play the original recording were left out on purpose, and the
standing rule is unchanged: the game's recordings, slices and anything made from them stay out of Git.

## What is here

- `t1_drum_kit_r3.json`: 127 voices as synthesis parameters (partials + noise bands + left/right gains). Ten kit voices are reused
  at fixed levels; 117 are single hits measured one by one and are not yet grouped into named instruments.
- `t1_drum_notes_r3.json`: every hit and note of the measured bars, the kit hits found in bars 5-12, the arrangement of bars 5-20,
  the bars 9-20 trims.
- `scripts/render_drums.py`: rebuilds the whole drum layer from those two files (needs `scripts/synth.py` beside it; numpy, scipy,
  soundfile, librosa). `python3 -I scripts/render_drums.py t1_drum_kit_r3.json t1_drum_notes_r3.json out.wav`
- `t1_drums_r3.mid`: the same hits as drum MIDI. The General MIDI note numbers are a rough choice.
- `listen/t1_whole_track_synth_drums_r3.mp3` (v3.5 pitched parts + this drum layer) and `listen/t1_drums_only_synth_r3.mp3`.
- `README.md`: the full record, round by round: method, checks, scores, dropped approaches, open points.
- `scripts/` other files: the analysis code as it ran. Paths are hard-coded to a scratch folder restored with the
  stone-age-music handover's `restore_workdir.sh`; they read the original recording, which is not in this bundle.

## State

- Score (`tone.py`, in the v3.5 mix): 1-4: 88% | 5-8: 89% | 9-12: 77% | 13-20: 75% | 21-28: 85% | all: 82%. v3.5 with slices: 98%.
- Nicholas's ear: bars 1-4 (round 1) "像"; whole track (round 2) "有些地方还不是特别像". Round 3 has not been judged by him.
- Finding: for bars 5-12 the v3.5 slice recipe is wrong for the kit sounds (a loud tuned-drum hit on step 2 of even bars is
  missing, five more hits are 2 to 5 dB off). Bars 13-20 agree with the recipe. See README.md, "State: round 3".

## Open

- Group the 117 per-hit voices of bars 21-28 into instruments (kick is done).
- Only the six kit sounds were checked under the pitched parts in bars 5-20; the other sounds there still follow the recipe.
- Bars 21-28 sit further from the original than bars 1-4, mostly below 900 Hz.
