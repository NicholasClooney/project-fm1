# Wi-Fi flasher is our own standalone app

Decided 2026-12-21. Scope: fm1-ram-portal Wi-Fi flasher v1. Status: active.

**Decision.**
1. The Wi-Fi loader/flasher is **our own standalone app**, not part of Tidepool.
2. **Tidepool Sleep 3 is the first supported target firmware**, not the owner of the flasher. Slot `[0xB9000, 0xD9000)`, 128 KiB, after config and before panel data at `0xDC000`.
3. The device test may write flash, in **three steps, each only after the user confirms on the spot**:
   - (a) flasher in RAM via `run-ram`, dry run only, no flash writes;
   - (b) full-chip backup first, then write the flasher slot and the modded MB;
   - (c) flash one real firmware over Wi-Fi.

**Why.** The flasher serves any firmware that passes the [support rule](2026-12-20-wifi-v1-support.md); tying it to Tidepool would couple its releases and flash layout to one firmware. Writes are needed to prove the resident slot and the new menu entry, and a stepwise ladder keeps each risk small and recoverable (REC → ROM + M-Flasher).

**How to apply.** Name and document it as "Wi-Fi flasher" in this experiment, never as a Tidepool feature. Run the [device test](../development/wifi-flasher-device-test.md) in order; stop at any failed step. This supersedes the "no device writes" and "RAM only" wording for that test only; everything else stays RAM only. Tonight (build night) no device access. Supported versions stay none until step (c) evidence exists.
