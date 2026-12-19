# Next steps, not round 0

Open work after the first calibration set. Nothing here is started; nothing downloads without sign-off.

## Model downloads (need vetting first)

Source separation (Demucs) and note transcription models are not installed. Before any download, propose exact choices to main: provenance (official repo or release), pinned version and commit, file checksums (SHA-256 recorded in the doc), an isolated directory under this experiment's `scratch/` (own venv, no global installs), and no sudo. Models stay out of Git.

## Fitting

CMA-ES (or another bounded optimiser) over FM voice parameters per part, scored by the ear model once it exists, not by raw spectral distance. Fit on the first 4.897 s, validate on the rest of the window and on other phrases and pitches; a looped repeat is not independent. Cache single-note renders by pitch and velocity.

## The ear model

A perceptual score calibrated against the user's blind rankings of the candidates in [candidates.md](candidates.md). Start from the rank order the user gives for c01-c13 and check that the model reproduces it before using it to drive fitting.

## Other

- Re-render M23 `g` and `latest-joint` over the 29.38 s window so they can join the set.
- Verify the V7 MIDI (Dry octave ambiguity at 53/65 and 55/67, Low is a trigger rather than a bass line) before trusting any emu comparison.
