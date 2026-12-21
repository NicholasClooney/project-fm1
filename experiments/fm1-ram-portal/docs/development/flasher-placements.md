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

## User notices and extra fields

`notices` (occupies, overwrites, risk, reinstall) are plain user-facing strings for the phone page. Each variant also has `kib`, `range` (inclusive end, e.g. `0xCE000-0xDBFFF`), `overwrites` and `next_to`. `overwrites` lists only data the install erases: "nothing (reviewed free space)" for every slot, since slots lie in free runs of the reviewed map. `next_to` names the user data stored right after the slot (Sleep 3 panel presets, AMB-1 panel settings, FMini-1 preset banks, Mutable Dreams preferences). It is not an impact: the install does not touch it. It is only what a spill-over from a growing neighbour would meet first. Both are null when unsupported (`kib` stays). Additive, schema stays 1.

The slot extent includes the 113 B Wi-Fi record, which sits in the last 128 B of the slot (per part B), so no space is needed beyond the range. The unpacked slot 0xBD000 overlaps the old fixed flasher slot [0xB9000,0xD9000) of earlier tests. That is the flasher's own former home, so nothing user-owned is erased, but a device that still has the old fixed copy has it partly overwritten. **Power-cut risk:** a cut during the self-write at 0xBD000 can lose both copies (old fixed slot and new). Recovery: re-run the flasher if it still starts, otherwise reinstall over USB MIDI from the phone ([M81 part C](../../wifi/m81-usbmidi/README.md)). See the [decision](../decisions/2026-12-21-flasher-self-preserve.md).

## Front of the VM vs the end

The front is [0x93000, ...), 12 KiB unclaimed in the reviewed profiles up to Sleep 3's objects at 0x97000, and fm1-dock starts at 0x96000.

| | Front (from 0x93000) | End (current choice, flush below the busy tail) |
|---|---|---|
| Free space | Only 12 KiB (0x93000-0x96000) in Sleep 3, 3 sectors. Far below 14 sectors. fm1-dock starts at 0x96000, FM1 Open V14 claims 0x7C000-0xFF000 (so nothing is free there) | 14 and 31 sector runs exist for four reviewed versions |
| App growth | The application slot is [0x4000, app_end) and app_end can sit anywhere up to 0xE0000, so a bigger build grows over the front | Growth reaches the end last |
| Loader cleanup | Sleep 3 slot-switch cleanup erases from 0x93000 (up to the old app end, for example [0x93000, 0xCE000)) | The cleanup range can still reach it (0xCE000 is its exact end, nothing beyond is erased in the reviewed case) |
| Verdict | Not usable as a default. Too small, and the most exposed to growth and cleanup | Used where a reviewed free run exists, else unsupported |

Front space could only host a flasher if the slot were shorter than 12 KiB, which neither variant is. Both stay at the end of the reviewed free runs.

## Other ways to learn runtime writes (options, none run)

Source review is slow and partial. Alternatives that need no new reading of source:

- Emulator sector trace: run the firmware in the existing emulator (`emu`), log every flash erase and program, exercise the UI paths, and turn the trace into a write map. Covers computed addresses that source reading misses, but only the paths exercised.
- Device before/after diff: back up the flash, use the firmware, read it back and diff the sectors. Real hardware behaviour, including the platform loader. Needs the device, so it is not done here and needs the user's confirmation on the spot ([device test rules](wifi-flasher-device-test.md)).

Either result would feed `reviewed` profiles and the same table. Recorded in ideas.md. Hardware block protection is also recorded there: firmware can clear the bits and protected writes are silently lost.

## Upstream lever: fm1-base

Most firmware builds on fm1-base. If its flash API refuses a reserved range, every rebuilt firmware keeps the flasher safe. Draft and proposal: [fm1-base reserved range](fm1-base-reserved-range.md).

## Limits

- Provisional: partial source review, not matched to package contents, same limits as [loader-gap-scan](loader-gap-scan.md).
- The slot is chosen per firmware as it runs. The previous firmware's slot-shrink or loader cleanup (for example Sleep 3 erasing [0x93000, 0xCE000)) when switching is not modelled here.
- Never infer safety from erased bytes. A rerun does not re-verify sources.
