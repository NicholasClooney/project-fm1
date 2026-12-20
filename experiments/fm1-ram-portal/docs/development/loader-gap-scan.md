# Per-firmware Loader gap scan

Run a local Python 3.11 standard-library report of every continuous candidate gap for each target version. A future installer can [choose a different address per target](../decisions/2026-12-20-loader-placement.md). No device access, network, firmware execution, input changes, generated files in Git or Flash writes.

## One command

From `experiments/fm1-ram-portal/`, the command is `python3 -B recovery/lab/analyzer/gaps.py --slim-kib 32 --full-kib 64`. Compare slim BLE and full BLE + Wi-Fi with an additional fixed 80 KiB budget. The first two budgets are configurable positive integers including boot and verification overhead. Round each up to whole sectors and print requested and rounded sizes. Final image sizes remain unmeasured.

Print the [Top 10 version summary](../../recovery/lab/analyzer/README.md#top-10-by-version) followed by Hub Top 20 details by snapshot rank, then coverage counts for all 530 entries. `--json` emits all rows and a separate section for local/source profiles on stdout. Include ID, version, SHA-256, evidence and limitations, gaps, largest gap, fits per size, transition warnings, boot status and `install_authorized: false`.

## Two parts under `recovery/lab/analyzer/`

1. **Evidence** owns `gap_inputs.py` and `test_gap_inputs.py`. Expose `targets()` yielding dictionaries with `id, version, sha256, rank, evidence, refs, windows, claims, install_end, unknowns`. Use physical byte integers, half-open window pairs, claim triples with reason, and null for missing data. Read [Hub CSV and cache](../../recovery/hub/report/README.md) by ID and exact hash. Keep both IDs sharing a hash. Use cache physical partition pairs as start and length. CSV ends are inclusive. Ignore relative member offsets and execution addresses. Reuse [flashmap.PROFILES](../../recovery/lab/analyzer/README.md) with their source pins, keeping snapshots separate unless package identity is proven.
2. **Scan and report** owns `gaps.py`, `test_gaps.py` and analyzer `README.md`. Reuse `flashmap.S` and `overlap`. Validate the full 1 MiB map. Within each evidenced search window, round boundaries inward and intersecting claims outward to 4 KiB, union overlapping or touching exclusions, then list all maximal remaining runs in address order. Account for boot, app slot, protected partitions, stores, samples, resources, OTA and reserved ranges. Explain excluded or unknown spans. For each gap show bounds, KiB, and first/last aligned start plus count for each fitting size (4 KiB stride). Report the largest by length, breaking ties by lowest address. Never join disjoint runs or require a common address.

## Evidence and limits

- Review Top 20 first. Encode only supported ranges with source references. M38 replaces the single-address Top 10 screen with per-version source windows. Keep the M36 review of ranks 11–20 separate. A VM partition is a possible search boundary with wipe risk. Package size, erased bytes and missing claims cannot establish a gap. Keep package-only or ambiguous rows `UNKNOWN` with null results and reasons. Show partial source estimates only within documented windows, labelled provisional. Distinguish zero fits in a screened window from unknown coverage elsewhere.
- **Transition.** Optional `--previous-id` selects an outgoing Hub row. Compare each target placement with old live data and known erase ranges separately. Flag potential tail cleanup `[new_end, old_end)` on shrink only with supported slot ends. If supplied, check `--previous-loader START:SIZE` (bytes) against incoming writes and the new copy to flag loss before handoff. Keep missing evidence, migration, wipe and rollback explicit. Never remove a target gap because one transition threatens it.
- **Boot.** Always report discovery as unverified. No assumption that the existing bootloader finds a moved copy, that the target app runs, or that a fixed pointer survives updates.

## Acceptance

Run `python3 -B -m unittest discover -s recovery/lab/analyzer` and both report modes offline. Check 530 rows, 529 hashes, Top 20 order, unmatched evidence, touching/overlapping claims, fragmented and tied gaps, exact fits, 65 → 68 KiB rounding and different starts per target. Sleep 3's documented `[0xB9000,0xDC000)` gives 140 KiB and 28/20 starts at 32/64 KiB. A synthetic old end of `0xCE000` threatens 84 KiB of that gap without changing residence. Verify unchanged inputs and no installation approval.
