# t1 bass rendered straight from the FM1 voice file

t1 v3.5's FM1 bass can now be rendered from the voice file, the MIDI file and the committed fit alone, with `tools/t1_bass_from_syx.py`. The cached `synth_only_t1_fm1_bass_v3_5.flac` and the missing "reference bass stem" are no longer needed. The new bass differs from the cached one by 63 dB below the signal and the full mix by 72 dB; the tone score is unchanged (98%). Measured on 2026-12-23 on the Mac build of the simulator. The user's ear has not judged the files yet.

## What v3.5 used

Read from `handover/scripts/fmbass_render.py` and confirmed by re-rendering:

- **Voice:** the scoop voice. `midi/delivered/sabgm_t1_fm1_bass_voice_scoop_v3_1.syx`, `sabgm_t1_fm1_bass_voice_big_slide_v3_4.syx` and `settings/fmb_v35_scoop.vced` (also `fmb_v31_scoop`, `fmb_v34_scoop`) hold the same 155 voice bytes. Algorithm 5, feedback 7, settings in `settings/fm_bass2_4.json`.
- **Notes:** 16 notes, the bar-start notes of bars 5 to 20: every low E (MIDI 40) and the low G (43) within 200 ticks of a bar start, on channel 0 of `t1_notes13.mid`. v3.5 was rendered with `small scooponly`, so the small-slide voice plays nothing: the other bass notes moved to the low keyboard part.
- **Pitch:** no pitch bend. The slide is the voice's own DX7 pitch envelope (rates 64, 40, 99, 0, levels 45, 50, 50, 37 from `settings/fm_pitch.json`). A low E starts 5.6 semitones flat and is within 0.1 semitone after 200 ms.
- **Loudness:** each note is played at velocity 100 and multiplied by its value in the `gains` list of `settings/v35.json`.
- **The reference stem** was used for one thing only: one gain for the whole line, the rms of the stem over bars 5 to 20 divided by the rms of the full FM bass line. No alignment and no pitch came from it.

## What changed

- `tools/t1_bass_from_syx.py` does what `fmbass_render.py ... small scooponly` did, with that one gain fixed at **+18.20 dB** (`GAIN_DB`). The value was recovered by least squares from the cached v3.5 bass. It reads a 163-byte `.syx` or a 155-byte `.vced`.
- `tools/t1_bass_compare.py` compares two bass renders note by note. `tools/test_t1_bass_from_syx.py` tests the renderer against a stand-in simulator.
- `handover/` is untouched.

## Run it

Inside a restored working folder (see [../technical/restore.md](../technical/restore.md)), from `experiments/stone-age-decode`:

    scratch/venv/bin/python -I tools/t1_bass_from_syx.py handover/midi/delivered/sabgm_t1_fm1_bass_voice_scoop_v3_1.syx handover/midi/t1_notes13.mid handover/settings/v35.json scratch/work/out/v/fmb_syx.wav
    cd scratch/work && ../venv/bin/python -I scripts/render3.py out/v/t1_notes13.mid out/v/drums4.wav out/v/v35.json out/v/t1_v35_syxbass.wav '{"bass_wav":"out/v/fmb_syx.wav","stems":true}'
    scratch/venv/bin/python -I tools/t1_bass_compare.py scratch/work/out/v/fmb_v35.wav scratch/work/out/v/fmb_syx.wav handover/midi/t1_notes13.mid

The simulator compiles into `lib/fm1-core/build/` on first use; `--fm1-core <folder>` points at another copy. The full mix holds the game drum layer: keep it under `scratch/` and never commit it.

## Measured differences, new against cached

| What | Cached v3.5 | New from `.syx` | Difference |
|---|---|---|---|
| Level, whole file | -26.39 dBFS rms | -26.39 dBFS rms | under 0.001 dB per note |
| Sample difference | | | 63.4 dB below the signal, largest 0.00098 of full scale, lag 0 samples |
| Overtones 2 and 3 against 1, low E | -3.9, -12.8 dB | -3.9, -12.8 dB | at most 0.001 dB |
| Overtones 2 and 3 against 1, low G | -3.9, -12.9 dB | -3.9, -12.9 dB | at most 0.001 dB |
| Onset (10% of note peak), low E / low G | 12.06 / 13.06 ms | 12.06 / 13.06 ms | 0 |
| Pitch of low E at 20, 50, 100, 200 ms | -5.60, -3.16, -1.64, -0.06 semitones | the same | at most 0.0025 semitones |
| Full mix | | | 72.3 dB below the mix, largest sample difference 0.00098 |
| Tone score (`tone.py`), bars 1-4, 5-8, 9-12, 13-20, 21-28, all | 117, 103, 85, 78, 112, 98% | 117, 103, 85, 78, 112, 98% | none |

The score needs the ten original tracks; both mixes were scored in the same restored folder.

## Open

- The 63 dB residual is not explained. Rounding to 16 bit accounts for about 75 dB, so part of it is likely the simulator built on Linux for the cached file and on macOS here. Not checked.
- The +18.20 dB is a measured constant, not a derived one: it still carries the loudness of the lost reference stem. Changing the voice or the notes means setting the bass level again, by fit or by ear.
- Whether the real FM1 plays this voice the same way is untested; sending it is the user's call.
