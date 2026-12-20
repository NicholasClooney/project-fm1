# Firmware Hub catalogue screen (64 KiB region)

Summary: `recovery/hub/report/` screens 530 FM-1 catalogue entries (529 distinct hashes) from thefirmwarehub.com, snapshot 2026-12-20 12:17 UTC, for a possible 64 KiB recovery region. Full method in [recovery/hub/report/README.md](../../recovery/hub/report/README.md) (Chinese).

- 504 entries have the VM at `[0x93000, 0xE9000)`. Only the top 10 were checked against source; do not extrapolate 4 of 10 to all 530.
- Candidate `[0xC2000, 0xD2000)` (16 sectors) did not overlap in the four projects checked (AMB, FMini, OberVave, Mutable Dreams). It is still inside the VM, so the old MB, user-data erase, updater and migration can break it. Nothing is safety-certified; do not write.
- `python3 recovery/hub/report/delta.py` compares a fresh catalogue with `cache.json` by SHA-256. It needs curl and downloads no firmware.
