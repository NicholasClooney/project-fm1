# M23-1 part A: source analysis tools

Python package `tools.m23_1.analysis` (run from experiments/stone-age-fm as `python -m tools.m23_1.analysis.<script>`, with `../../scratch/marinas-lab/venv/bin/python`) that analyse the first ~9 s of `sabgm_t0.wav`. Outputs go to `../../scratch/m23-1-out/analysis/` (git-ignored). Findings: [docs/research/m23-1-source-analysis.md](../../../docs/research/m23-1-source-analysis.md).

Run in this order: `bands.py`, `separate.py` (HPSS, band split, NMF), `onsets_cluster.py`, `xcorr.py` / `resample_match.py` (template matching, speed-ratio grid), `first_hit.py`, `cross_track.py`, `t1_copies.py`, `hit_anatomy.py`. `common.py` loads 8-bit and 16-bit WAVs onto one scale.
