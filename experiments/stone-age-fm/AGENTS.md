# stone-age-fm agent notes

Experiment notes for `experiments/stone-age-fm`. Repo-wide rules (commits, branches, changelog, releases) are in the root [AGENTS.md](../../AGENTS.md).

- Run everything from this folder with relative paths: `uv run engine.py --dry-run`, `uv run python -m unittest discover -p 'test_*.py'`. `fm1` and `emu` come from `lib/fm1-core` (workspace dependency).
- Tools under `tools/` run from this folder as modules (`python -m tools.marinas.runner`). Tests, both forms: `uv run python -m unittest tools.test_fm1_organ tools.test_stoneage_grammar` from this folder; `test_instrument_recipes` from inside `tools/` (`cd tools && python -m unittest test_instrument_recipes`, it imports its sibling directly). `tools/marinas/tests` (`python -m unittest discover -t . -s tools/marinas/tests`) and `tools/m23_1/*/test_*.py` (`python -m unittest tools.m23_1.audit.test_metrics tools.m23_1.blind.test_blind tools.m23_1.synth.test_synth`) need numpy and scipy: use `../../scratch/marinas-lab/venv/bin/python`.
- `scratch/` is gitignored and holds audio, venvs and model data. **The old data and the shared venv still live in the repo root `scratch/`** (not moved by M26), so from this folder they are `../../scratch/...`: venv `../../scratch/marinas-lab/venv/bin/python`, data `../../scratch/{marinas-lab,m23-1-out,stems,...}`. Commands in the docs use those paths. `tools/m23_1` and `tools/marinas/night.py` find the data by searching upward and work either way; other tools default to cwd-relative `scratch/...`, so pass `../../scratch/...` explicitly (or put new data in this folder's own `scratch/`). Worktrees under the root `scratch/` do not hold the data; reach it with the same relative `../../scratch` only from the main checkout, otherwise use the absolute location of the main checkout's `scratch/`.
- `docs/` holds `technical/`, `research/`, `product/` and `decisions/`, each indexed by its `README.md`. Record every idea the user raises in [docs/product/ideas.md](docs/product/ideas.md), with its status and outcome.
- Voices (`voices/*.vced`) and profiles (`profiles/*.json`) are tracked; audio is never tracked.
- Never touch the FM1 hardware in tests: no BLE, no audio output.

## Decisions

Standing decisions: none yet. Area decisions are indexed in [docs/decisions/README.md](docs/decisions/README.md); read the entries for your area first. Areas: none yet.
