# project-fm1 agent workflow

Real-time generative music engine for the M-VAVE FM1 FM synthesizer, controlled over BLE MIDI.

- Work from the repository root with relative paths. Run `git` directly, never through `git -C` or after a `cd` elsewhere.
- This is a monorepo: shared code in `lib/`, one folder per experiment in `experiments/` (indexed in [experiments/README.md](experiments/README.md)), repo-level files at the root. **Before working in an experiment, read its `AGENTS.md`** (for example [experiments/stone-age-fm/AGENTS.md](experiments/stone-age-fm/AGENTS.md)). Run an experiment's code and tests from its own folder. Each experiment has its own gitignored `scratch/`.
- The root `pyproject.toml` is a uv workspace over `lib/*` and `experiments/*`; run `uv run` from inside the member folder. Shared code (`lib/fm1-core`: `fm1`, `emu`) is imported by its module name.
- `README.md` is for people: what the project is, why, its status, how to try it and how to contribute. Repo-level technical detail goes in `docs/` (`docs/development/`, `docs/decisions/`, see [Decisions](#decisions)); an experiment keeps its own `docs/{technical,research,product,decisions}/` the same way. One topic per file, with a one-line entry in that folder's `README.md`, which is its index. A new folder gets its own `README.md` and a line in the parent index. Name each file after its topic (`docs/technical/save-format.md`) so it can be found by name or search.
- Keep docs concise and practical. Open each doc with a short summary. When agents are likely to repeat a mistake, add a short note in the doc they will read for that task.
- Record every idea the user raises in the matching experiment's `docs/product/ideas.md`, with its status and outcome.
- Track source and docs only: build output, generated files, screenshots and secrets stay out of Git.
- **Memory-heavy jobs (audio, sample matching, rendering, models): at most 2 processes at once.** Run one first and measure its peak memory (`/usr/bin/time -l`); keep peak × parallel jobs under 16 GB. Throttle with `xargs -P 2` or similar, never a `for` loop with `&` that starts them all at once. On 2026-12-24, 13 sample-matching jobs started together used about 39 GB and crashed the Mac.
- Run tests in the background, without opening windows or taking focus. Tests advance an injected clock instead of waiting on wall time, and wait for conditions with a generous deadline.

## Decisions

Standing decisions, which apply to every task:

- None yet.

Area decisions are indexed by area in [docs/decisions/README.md](docs/decisions/README.md): before working in an area, read its entries there. The areas:

- `firmware`: custom FM1 firmware under `firmware/` (Tidepool as a squashed subtree). Read [docs/development/tidepool-import.md](docs/development/tidepool-import.md) before touching it; firmware ideas live in [docs/product/ideas.md](docs/product/ideas.md).

Areas grow with the project. Record a new decision as its own file there; when no area fits, add one here as `` `area`: what it covers ``. A standing decision also gets a line in this section.

## Git

- Conventional commits: `feat(scope): ...`, `fix(scope): ...`, `docs`, `chore`, `test`, `refactor`. Imperative subject, lower case after the colon.
- Keep `main` linear. Work on a branch, rebase it onto `main`, and land it with `git merge --ff-only`.
- Push only when the user asks. After a significant change or several commits since the last push, ask the user whether to push.

## Versioning

Releases follow semantic versioning, `vMAJOR.MINOR.PATCH`, derived from conventional commits on the first-parent history of `main`: a `!` subject (`feat!: ...`, `fix(api)!: ...`) bumps MAJOR, a `feat` bumps MINOR, a `fix` bumps PATCH; other commit types do not change the version. Tag only when the user asks, with an annotated tag equal to the derived version: `git tag -a vX.Y.Z -m "vX.Y.Z"`.

Every feat and fix commit adds its own changelog note file, then refreshes CHANGELOG.md: see [docs/development/changelog-notes/README.md](docs/development/changelog-notes/README.md).

## Release

Releases are cut by hand with the `release` skill.

- Version files: none yet.
- Checks: none yet.
- Prep commit: `chore: release vX.Y.Z`.
- Title: `project-fm1 vX.Y.Z`.
- Notes: a short summary of what changed for users.
- After release: none.
