# stone-age-fm-mk2 agent notes

Repo-wide rules are in the root [AGENTS.md](../../AGENTS.md). Run everything from this folder with relative paths.

- Review page: `uv run python -m review [--data-dir scratch/review] [--new]`; tests: `uv run python -m unittest review.test_server`. Stdlib only.
- `scratch/` is gitignored and holds audio and results. Candidates (`candidates/`) are owned by a separate worker.
- Record every idea the user raises in [docs/product/ideas.md](docs/product/ideas.md).
