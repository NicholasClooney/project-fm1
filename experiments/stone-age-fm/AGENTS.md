# stone-age-fm agent notes

Experiment notes for `experiments/stone-age-fm`. Repo-wide rules (commits, branches, changelog, releases) are in the root [AGENTS.md](../../AGENTS.md).

- Run everything from this folder with relative paths: `uv run engine.py --dry-run`, `uv run python -m unittest discover -p 'test_*.py'`. `fm1` and `emu` come from `lib/fm1-core` (workspace dependency).
- Tools under `tools/` run from this folder as modules (`python -m tools.marinas.runner`). Their own tests: `tools/test_*.py` (run inside `tools/`), `tools/marinas/tests` and `tools/m23_1/*/test_*.py` (need numpy and scipy; the `scratch/marinas-lab/venv` python has them).
- `scratch/` here is gitignored and holds audio, venvs and model data. Tools that search upward for `scratch/marinas-lab` (`tools/m23_1/paths.py`, `tools/marinas/night.py`) also accept data left in a parent checkout's `scratch/`.
- `docs/` holds `technical/`, `research/`, `product/` and `decisions/`, each indexed by its `README.md`. Record every idea the user raises in [docs/product/ideas.md](docs/product/ideas.md), with its status and outcome.
- Voices (`voices/*.vced`) and profiles (`profiles/*.json`) are tracked; audio is never tracked.
- Never touch the FM1 hardware in tests: no BLE, no audio output.

## Decisions

Standing decisions: none yet. Area decisions are indexed in [docs/decisions/README.md](docs/decisions/README.md); read the entries for your area first. Areas: none yet.
