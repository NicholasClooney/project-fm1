# Keep the handover verbatim

Decided 2026-12-23, at import.

`handover/` holds the bundle exactly as it came in the zip: same layout, same bytes, hard-coded paths included. The guide and the research log stay there too, indexed from `docs/research/`, instead of being moved into `docs/`.

Why: `restore_workdir.sh` finds everything relative to itself, the guide and log refer to `scripts/` and `settings/` by those paths, and an unchanged copy can be compared with the zip at any time.

How to apply: do not edit, rename or reformat files in `handover/`. New scripts go in `tools/` or a new folder, new docs in `docs/`. When a handover script needs a change, copy it out first.
