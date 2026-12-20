# Static recovery partition screen

Python 3.11+, standard library. No hardware calls, firmware execution, archive decoding or writes to inputs. All intervals use physical byte offsets, exclusive end, 4 KiB sectors. Read REPORT.md first.

```sh
python3 -B flashmap.py --report
python3 -B flashmap.py --kib 124
python3 -B flashmap.py /path/to/tp/firmware --previous-end 0x93000
python3 -B flashmap.py /path/to/Tidepool-BT-Sleep3.fwsc --previous-end 0xCE000
python3 -B -m unittest -v test_flashmap
```

Inspection mode exits 3 for a conflict, 4 for unverified, 2 for bad inputs. No output authorizes a write. Report mode prints the fixed matrix and exits normally. The CLI accepts one source folder or package. Package matching uses SHA-256 only for exact known packages, currently Sleep 3. The eight public profiles represent manually audited snapshots, not released package attestations or a crawl of every Hub entry. An unrecognized .fwsc returns UNKNOWN. A source folder is screened for literal fm1-base APP_STORE_MAP pairs plus app_end, not matched to curated claims. Computed maps and custom stores require separate review.

## Reproduction

Each public row in REPORT.md links to pinned source files with line numbers. Download those source snapshots at the commits in profiles.json, naming each directory REPO-main beneath a common parent. Run `python3 -B verify_sources.py /path/to/parent /path/to/tp` with the extracted Sleep 3 source. Each referenced file is checked against its captured SHA-256. The profile claims themselves are hand-reviewed inputs. A changed file or unverified release needs new review. No third-party sources are bundled with the profiles.

## Why even the TP gap is provisional

- Standard fm1-base A/B saves occupy two sectors per object. Sleep 3 ends the config pair at 0xB9000 and starts panel data at 0xDC000, leaving 35 sectors between them. Loader staging is at 0xE0000. The custom 140 KiB interval is not a hardware partition.
- The outgoing app matters. Sleep 3 build.py line 972 enables slot-switch cleanup. If a previous valid app ends at 0xCE000, ldr_core.c lines 230–241 can erase [0x93000,0xCE000) when installing Sleep 3. This intersects 84 KiB of the proposed reserve. For other loaders this is a conservative scenario, not an assertion of identical behavior.
- Check writes from both running apps, both loaders, first boot, migrations, restore, wipe and settings changes. The matrix omits unverified areas rather than inventing a free-space map. It cannot check unknown app_steps, additional resources, APP_STORE_HOME migrations, full-chip restores, alternate installer paths, driver effects or power loss. Stock V15/V16 are unverified. Never infer safety from erased bytes.
- Before authorizing a specific transition, pin old/new images and loader hashes, verify real sector traces in a simulator, reject every out-of-policy erase/program request, validate a RAM-only recovery test and independent USB rescue, and make a verified off-device backup. A warning alone cannot prevent the next firmware from writing over recovery.

## Per-target Loader gaps

From the experiment root with Python 3.11+, run the [offline scan](../../../docs/development/loader-gap-scan.md).

```sh
python3 -B recovery/lab/analyzer/gaps.py --slim-kib 32 --full-kib 64
python3 -B recovery/lab/analyzer/gaps.py --json --previous-id melodee --previous-loader 0xB9000:65536
python3 -B -m unittest discover -s recovery/lab/analyzer
```

Slim BLE and full BLE + Wi-Fi are independent total budgets including boot and verification. Each rounds up to 4 KiB. The Top 20 text report lists every continuous run by address. First and last starts are inclusive with a 4 KiB stride. JSON adds the whole catalog and separate local profiles. Addresses are physical bytes. Search windows round inward, exclusions outward. Claims outside a window remain visible for transition analysis. Never infer free space outside the reviewed windows.

Read coverage separately for strict package evidence and provisional source estimates. Each bucket gives rows, summed known installs and rows lacking install counts. Add the three buckets to get each denominator. Unknown layouts stay in the totals. Zero means no fit inside screened windows only. IDs sharing a hash count separately. Install counts measure snapshot activity, not unique devices.

### Top 10 by version

The first table compares slim (32 KiB), full (64 KiB) and extended (fixed 80 KiB) by default. The first two sizes follow the CLI flags. For each version the table shows the largest single run (lowest address on ties), the number of aligned starts across **all** runs and unresolved blockers. Overlapping starts are alternatives. In JSON read `hub[:10]` in rank order, then each row's `provisional.largest`, `fits` and `unknowns`. A missing review leaves reasons on the strict row. Read `coverage.top10` for separate totals per budget across 10 IDs and 94,412 recorded installs. Never sum installs across budgets.

`top10_a.py`, `top10_b.py` and `top10_c.py` supply source windows and exclusions by ID. The original Hub link remains an identity check. Its fixed 64 KiB test interval no longer defines the search. The version, package SHA-256 and cache mapping must agree with the pinned review. Every window must lie inside that package's VM. An empty window list leaves fits unknown even when some exclusions are known. A fully excluded reviewed window yields zero starts and no largest run. Ranks 11–20 retain their earlier source screens. All strict package layouts remain unknown.

Conditional erase ranges are excluded in full even when cleanup needs a matching update record. This models possible loss without predicting sector contents. Identical claim triples count once. Different reasons for the same sector remain visible, with the union subtracted once.

In this snapshot amb 1.3.3 (276 KiB), fmini 2.6.0 (136 KiB) and mutable 2.5 (96 KiB) have provisional candidates at all three default sizes, covering 19,115 of 94,412 installs. jiant V10.9.28 has only 8 KiB left. The other six have no remaining sectors in the screened VM. Across the Top 20, six IDs cover 28,601 of 126,101 installs. The other 510 catalog IDs remain unscreened. These counts cannot establish bootability, migration safety or a Wi-Fi recommendation.

Transition warnings give affected starts within each gap. Old data, erase ranges, possible slot shrink and new-copy overlap remain separate. The previous Loader argument uses byte start and size, expanded to touched sectors. Incoming write and erase hits can indicate loss before handoff. A null tail means missing ends and an empty tail means no shrink. Empty hit lists cannot rule out undocumented operations. No transition changes the target's candidate count. Boot discovery remains unverified and installation is never authorized.
