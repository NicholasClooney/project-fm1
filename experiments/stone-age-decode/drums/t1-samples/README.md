# t1 sample drum kit

t1's drum layer as data, played by `tools/t1_sample_drums.py` from two freely licensed SoundFonts. See [../../docs/research/t1-sample-drums.md](../../docs/research/t1-sample-drums.md).

- `kit.json`: the banks (file and SHA-256) and one voice per drum sound: sample, pitch shift, shaping, gain and pan.
- `extra_strikes.json`: strikes the detected pattern lacks, found by `tools/t1_sample_onsets.py` and offered to the level fit (`notes --extra`), which keeps those that help.
- `t1_drums_notes.json`: every strike as bar, 16th step and voice, with its level in dB against the voice's gain and, for the low drum, how long it is held.

No audio belongs here: the banks and every render stay under `scratch/`.
