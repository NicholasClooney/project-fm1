# Marinas G fit

**Summary:** `tools/marinas/` splits Marinas into score events, physical timbre params, performance and a stateless cached renderer, then fits timbre in two levels. On the same protocol G improves F's loss only slightly (train 0.293 to 0.286, held-out 0.548 to 0.527); F's gain-boundary hits persist, so they are not mainly a symptom of a wrong physical model. No "percent restored" claim is made.

## Layers
- `events.py` Note/Score (pitch is MIDI float; `confirmed=False` marks untrusted notes), `params.py` bounded TimbreParams (pitch and tuning never live here), `perf.py` Performance (velocity, vibrato, glide), `registry.py` + `instruments.py` instruments grouped from F's components (drum = skin+palm+ring, woodblock, bass, tone, flute), `render.py` `render(score, params, perf, seed)`.
- Renderer caches per component, keyed by the params that component uses, its notes and the seed. Per-note RNG streams make window renders equal full renders. No source audio is read.
- `fit.py`: inner = F's gain fit (L-BFGS-B on cached STFTs, unconfirmed notes down-weighted); outer = bounded Powell over normalised physical params, or seeded resumable `fit_round`. `MultiInner` shares one timbre across excerpts.
- `marinas_score.py` is F's hand arrangement as events. `g_run.py` runs ablations, `g_demo.py` writes stems and a new melody.

## Protocol
Seed 98. Fit on bars 0-1 only. Held-out: bar 2 (F's test bar) and bars 3-7 (flute included, never fitted). Selection uses train loss only. `fmetric` is F's log-magnitude STFT loss (lower is better, not a percentage). Reference: `reference/clip.wav`, local only.

## Results (G rows: physical group searched, gains refit per candidate)
| Run | train fmetric | b2 | b3-7 | LF gap dB (b3-7) | gain hits | cand. | s |
|---|---:|---:|---:|---:|---:|---:|---:|
| F archived engine (`Marinas-F.wav`) | 0.289 | 0.484 | 0.544 | 2.1 | - | - | - |
| gains all 1 (E-like, new renderer) | 0.323 | 0.490 | 0.529 | 3.9 | - | - | - |
| F gains in G renderer | 0.293 | 0.491 | 0.548 | 2.1 | 8 | 1 | 0.5 |
| gains bounds 0.05-6 | 0.291 | 0.489 | 0.545 | 2.1 | 5 | 1 | 0.4 |
| bass harmonics | 0.293 | 0.490 | 0.546 | 2.1 | 8 | 290 | 65 |
| drum modes | 0.292 | 0.491 | 0.546 | 2.1 | 7 | 247 | 57 |
| pitch drop | 0.292 | 0.493 | 0.547 | 2.1 | 8 | 169 | 52 |
| noise bandwidth | 0.276 | 0.478 | 0.547 | 2.1 | 7 | 401 | 103 |
| tails | 0.290 | 0.482 | 0.530 | 1.8 | 8 | 401 | 124 |
| room | 0.289 | 0.483 | 0.541 | 2.1 | 8 | 301 | 159 |
| wood resonance | 0.286 | 0.490 | 0.545 | 2.1 | 8 | 401 | 110 |
| **all groups (G_all)** | 0.286 | 0.481 | 0.527 | 2.2 | 8 | 401 | 107 |

Other score dims (b3-7) barely move: onset 0.20-0.21, decay_env 3.3-3.4, multiscale_spec 4.9-5.05; full dicts in `../../scratch/marinas-lab/g/summary.json`. Run: `python -m tools.marinas.g_run --ref ... --f-wav ... --out ../../scratch/marinas-lab/g` (resumable; evaluations in `evals.jsonl`).

## Reading it
- Noise bandwidth helps the train bars most but not b3-7; tails and G_all help held-out b3-7 most. Gains are 1-3 % effects, within what a different noise seed changes: do not read them as proven.
- Gains still hit bounds with wider bounds and with every physical group free, so these gain extremes reflect the objective (and missing score detail) more than a wrong drum/wood model. F's tail gains for wood/skin stay pinned.
- Per-note RNG means the G renderer is not bit-identical to F (deterministic parts correlate 0.97-0.9997; noise parts differ by realisation).
- Caps: each search stopped at 400 evaluations (candidate cap), so "all groups" is not converged.

## Notes for agents
- Use `fit.load_ref`; `audio_io.load_mono` misreads float32 WAVs.
- Adding an instrument: `REGISTRY.add_params([...])` then `REGISTRY.add_instrument(Instrument(...))` with Components listing the params they use; the cache invalidates only those.
- Files: audio and run output stay in `scratch/marinas-lab/g/` (ignored); stems `stem_*.wav`, `new_melody.wav`, per-run WAVs there.
