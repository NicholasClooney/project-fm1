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
