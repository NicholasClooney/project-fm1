# Marinas F reproduction

Researched 2026-12-19. Status: concluded.

**Summary:** The Marinas Lab F baseline reproduces locally. `lab.py render` gives a WAV byte-identical to the archived `examples/Marinas-F.wav` in about 5 s, and `verify.py` reports 0 difference. `lab.py fit` reproduces the archived loss numbers exactly but drifts slightly in gains (newer NumPy/SciPy). G work can start from this baseline.

**Question:** Does the handoff's F version (preset, engine, fitter) run on this machine and match the archived result?

**Constraints:** Offline, no windows, no audio in git. Reference audio (`reference/clip.wav`) is local only. The StoneAge project is untouched.

**Assumptions:** The handoff in `scratch/marinas-handoff/` is the complete package. Handoff states it was tested on Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0.

**Findings:**

Setup: the package was copied to `scratch/marinas-lab/f-baseline/` (git-ignored) with its own `.venv`. Versions here: Python 3.15.2, NumPy 2.5.5, SciPy 1.18.1 (newer than the handoff's).

| Step | Command (in `f-baseline/`) | Time | Result |
|---|---|---:|---|
| render | `python lab.py render preset.json --out runs/baseline` | 4.7 s | 18.53 s, 44.1 kHz mono; SHA-1 `fcacb469...` equals `examples/Marinas-F.wav` |
| verify render | `python verify.py runs/baseline/Marinas-F.wav` | 0.15 s | `RMS difference 0.0 peak 0.0`, passes |
| refit | `python lab.py fit reference/clip.wav --out runs/refit` | 1.7 s | 26 evaluations, L-BFGS-B converged (relative reduction) |
| verify refit | `python verify.py runs/refit/Marinas-F.wav` | 0.1 s | `RMS difference 1.7e-05 peak 9.2e-05` (inaudible, not bit-exact) |

Loss (log-magnitude STFT, lower is better), refit run, matches the handoff table:

| Span | E | F | Reduction |
|---|---:|---:|---:|
| First two bars (train) | 0.322550 | 0.288605 | 10.52% |
| Third bar (held out) | 0.488952 | 0.484415 | 0.93% |

Refit gains differ from `preset.json` in the 3rd to 4th digit (for example `bass_low_attack` 0.82885 vs 0.82918) because the optimizer path depends on library versions. The loss values are identical to six digits.

Timing is far below what the handoff implies for a full fit: a refit is under 2 s because only two bars of STFTs are cached and the 24-dimension fit takes 26 evaluations. A G fit with physical parameters that invalidate the caches will cost much more, so record candidate counts and times.

**Conclusion:** F is reproducible. Use `render` output as the exact baseline (bit-identical) and `verify.py` as the regression check on it. Do not expect `fit` output to be bit-identical across library versions; compare its loss, not its WAV. Pinning the 3.12 / NumPy 2.3 / SciPy 1.17 stack is not needed for render.

**Outcome:** Baseline kept in `scratch/marinas-lab/f-baseline/` (ignored): `preset.json`, `examples/`, `runs/baseline`, `runs/refit`, logs. No code was added to git. Next: G (not started, held by the interface agent).
