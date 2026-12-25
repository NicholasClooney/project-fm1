# t1 drums, Duet round 3

t1's drum and percussion layer as synthesized voices plus a note list, built on t1 v3.5 in the user's Claude Duet task "复刻 t1 的鼓和打击乐" (2026-12-24) and imported on 2026-12-25 (mission M100). Round 3 has not been judged by ear. What the import checked and measured: [../../docs/research/t1-duet-drums-r3.md](../../docs/research/t1-duet-drums-r3.md).

## What is here

- `handover/`: the bundle as received, byte for byte (`fm1-t1-drums-handover.zip`, 3,561,795 bytes, sha256 `ddc24ca708d170496a0a28806082e2b155413494993629220d657005809a5740`). Do not edit it. Start at [handover/HANDOVER.md](handover/HANDOVER.md); the record of all three rounds is [handover/README.md](handover/README.md).
  - `t1_drum_kit_r3.json`: 127 voices as parameters (partials, noise bands, left and right gains). No audio.
  - `t1_drum_notes_r3.json`: every hit and note, the arrangement of bars 5 to 20 and the trims of bars 9 to 20.
  - `t1_drums_r3.mid` (Git LFS): the same hits as drum MIDI, with rough General MIDI note numbers.
  - `scripts/render_drums.py` and `scripts/synth.py`: rebuild the layer from the two JSON files. The other scripts are the analysis as it ran in Duet: they read the original recording and pickles from hard-coded paths and are kept as a record, not as tools.
  - `listen/` (two mp3 files): **local only**, ignored by Git like all audio here. They hold no game audio (checked, see the research doc) and can be rebuilt.
- `tools/`: the import's own checks, written for M100.

## Rebuild the layer

From `experiments/stone-age-decode`, with the venv of [../../docs/technical/restore.md](../../docs/technical/restore.md). `-B` keeps Python from writing a cache into `handover/`.

    H=drums/t1-duet-r3/handover
    mkdir -p scratch/duet-r3
    scratch/venv/bin/python -I -B $H/scripts/render_drums.py $H/t1_drum_kit_r3.json $H/t1_drum_notes_r3.json scratch/duet-r3/drums_r3.wav

It prints `peak 0.784`, takes about 8 seconds and 1.7 GB. With numpy 2.5.5, scipy 1.18.1 and librosa 1.0.1 on an Apple silicon Mac the file's sha256 is `c2273ee295b66b3114face5c50d66539100efc33fe8fa0ed12a03986cb3700f2`; other versions may differ in the last bit. `synth.py` needs numpy 2.0 or later (`np.trapezoid`).

The whole track is v3.5 with this layer in place of the drum slices, inside a restored working folder (`scratch/work`):

    cd scratch/work
    ../venv/bin/python -I scripts/render3.py out/v/t1_notes13.mid ../duet-r3/drums_r3.wav out/v/v35.json out/v/t1_v35_syn_r3.wav '{"bass_wav":"out/v/fmb_v35.wav"}'

It prints `peak 0.825`. That mix holds no recording, but it is audio and stays out of Git.

## The checks in `tools/`

All run with `scratch/venv/bin/python -I`. Each prints its usage in its first lines.

- `compare_listen.py`: a Duet mp3 against a local rebuild, with the local rebuild sent through the same mp3 step as the baseline.
- `trace_check.py`: looks for a trace of the original recording in a Duet mp3 beyond what the rebuild explains.
- `spots.py`: level at the nine spots of the Duet finding in bars 5 to 12, rebuild minus original.
- `listen_clips.py`: cuts the per-section listening clips (original, then v3.5 with this layer). Its output holds game audio: write it to `scratch/` only.

## Mistakes to avoid

- The bundle came from another session: read a script before its first run, and never load a pickle its analysis scripts name.
- Clips and comparison files that play the original stay in `scratch/`. Only the JSON, the MIDI, the scripts and the docs are in Git.
- `tone.py` figures in the handover (82% and so on) rank versions against the ear; use `tools/ear_score.py` and `tools/check_part.py` and treat both as filters.
