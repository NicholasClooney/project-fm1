# Audio to MIDI tools bake-off

Researched 2026-12-18 (M21 part A). Status: partly run. Basic Pitch (full mix and on Demucs stems) and transkun were scored on two scenes; YourMT3 was not run; MuScriptor was skipped (gated weights).

**Summary:** For StoneAge FM game music the best free route on this Mac is Basic Pitch, run per Demucs stem (bass, other, vocals) with a simple onset-based drum track. transkun is a piano model and scores worse. No tool gives instrument labels that mean anything for FM tones, so treat the stem as the "instrument". Transcripts are rough: use them for statistics and rules, never commit them.

**Question:** Which free local tool turns `sabgm_*` audio into the best multi-track MIDI?

**Assumptions:** Scores come from our own proxy, not hand-made ground truth: the MIDI is rendered with a sine-plus-harmonics synth and compared with the audio. It was not checked by ear.

## Method

`tools/audio_to_midi.py eval WAV MID [STEMDIR]`: chroma correlation (CQT chroma of audio vs render, frames with energy), onset F1 within 50 ms against librosa onsets of the mix, and per-stem coverage. Run in a venv with `demucs basic-pitch onnxruntime 'numpy<2' 'setuptools<81' pretty_midi librosa mir_eval transkun`.

## Results

| Tool | Town `sabgm_t1` chroma / onset F1 | Battle `sabgm_b0` chroma / onset F1 | Notes |
|---|---|---|---|
| Basic Pitch, full mix | 0.85 / 0.43 | 0.95 / 0.74 | One track, fewest notes |
| Basic Pitch on Demucs stems | 0.80 / 0.67 | 0.96 / 0.51 | Four tracks. F1 counts drum onsets, so it is inflated |
| transkun, full mix | 0.73 / 0.50 | 0.92 / 0.47 | Piano model, 60 s CPU per 67 s track, needs a `torch.jit.script` patch on torch 2.16 |
| YourMT3+ (MoE multi) | not run | not run | Weights are public on the HF space `mimbres/YourMT3`; needs its own env (transformers 4.45.1, numpy 1.26.4) |
| MuScriptor | not run | not run | Weights gated behind a Hugging Face login |
| Logic, Ableton | not used | not used | Not installed |

## Notes for agents

- Demucs puts most FM-synth energy in the bass and drums stems; "other" is thin and "vocals" is mostly spurious notes.
- Basic Pitch needs `setuptools<81` (resampy imports `pkg_resources`).
- Reproduce all scenes: `tools/audio_to_midi.py batch WAVDIR STEMROOT scratch/transcripts`. Output is gitignored.

**Outcome:** Use Basic Pitch per stem for all scenes. YourMT3 remains untested.
