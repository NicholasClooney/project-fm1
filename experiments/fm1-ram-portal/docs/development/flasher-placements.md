# Flasher placement table

`recovery/hub/report/placements.json` says, per firmware package SHA-256, where the Wi-Fi flasher may rewrite itself after that firmware is flashed: one slot for the packed flasher (14 sectors, 56 KiB) and one for the unpacked one (31 sectors, 124 KiB), or `unsupported` with a reason. M81 part A. M82 and MB read it. Nothing here authorizes a flash write.

## Run

```sh
python3 -B recovery/lab/analyzer/placements.py > recovery/hub/report/placements.json
python3 -B recovery/lab/analyzer/placements.py new-catalog.json   # flag new hashes
python3 -B -m unittest discover -s recovery/lab/analyzer           # from this folder
```

Offline, standard library only. Static data (catalog hashes, names, versions, VM bounds) comes from `cache.json` and `FM1-Hub-530.csv` automatically. Runtime write maps come only from the already reviewed profiles: the Top 10 (`top10_a/b/c.py`) and Tidepool Sleep 3 (`profiles.json`). Every other hash is `unsupported`, reason `needs review`. A hash in a newer `catalog.json` that is not in `cache.json` is listed as `needs review: new hash, not in cache`, so a rerun shows what to review next.

## Schema (shared with M82)

`schema`, `generated`, `catalog`, `sizes.{packed,unpacked}.{bytes,sectors}`, and `versions[]` with `sha256`, `name`, `version`, `reviewed`, and `packed` / `unpacked` as `{status: ok|unsupported, slot, sectors, reason}`. `slot` is a flash byte address string such as `0x000CE000`, 4 KiB aligned, null when unsupported. Reviewed versions come first.

## Slot choice

The wish is the last part of the user-usable VM, but it is busy: panel data at 0xDC000 (Sleep 3, AMB), OTA staging from 0xE0000, and samples (SLOOP, Skiff, Felucca, X0X) up to 0xDBFFF. So per version the script takes the highest sector-aligned start inside a free run of the reviewed source window (existing `gaps.py` screen: boot, protected areas, claimed stores and conditional erases subtracted). The slot ends flush against the busy area. The reason text says which run and why.

Current result (catalog 2026-12-20 12:17 UTC): packed fits AMB-1 1.3.3 (0xCE000), FMini-1 2.6.0 (0xCE000), Mutable Dreams 2.5 (0xCC000) and Sleep 3 (0xCE000). Unpacked fits AMB-1 (0xBD000), FMini-1 (0xBD000) and Sleep 3 (0xBD000). The other reviewed Top 10 have no free run that large. The remaining 519 hashes need review.

## Limits

- Provisional: partial source review, not matched to package contents, same limits as [loader-gap-scan](loader-gap-scan.md).
- The slot is chosen per firmware as it runs. The previous firmware's slot-shrink or loader cleanup (for example Sleep 3 erasing [0x93000, 0xCE000)) when switching is not modelled here.
- Never infer safety from erased bytes. A rerun does not re-verify sources.
