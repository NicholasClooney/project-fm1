# stone-age-fm-mk2 agent notes

Repo-wide rules are in the root [AGENTS.md](../../AGENTS.md). Run everything from this folder with relative paths.

- Pairwise phone review: [docs/technical/pairwise-review.md](docs/technical/pairwise-review.md) (`python -m review.pairwise`).
- Review page: `uv run python -m review --round N [--new]` (data in `scratch/rounds/roundN`) or `--data-dir DIR`; tests: `uv run python -m unittest review.test_server`; JS check: `node --check review/app.js`. Stdlib only.
- `scratch/` is gitignored and holds audio and results. Candidates (`candidates/`) are owned by a separate worker.
- Record every idea the user raises in [docs/product/ideas.md](docs/product/ideas.md).
- Stems and MIDI from a wav: `python3 tools/run_stems.py INPUT.wav` (venvs in `scratch/tools/`, see [docs/technical/toolchain.md](docs/technical/toolchain.md)).
