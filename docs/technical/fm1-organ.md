# FM1 drawbar organ

Run `uv run python -m tools.fm1_organ` from the repo root with the BLE port free. Start at low speaker volume. After about seven seconds, listen for one three-second C3 G3 C4 E4 chord (MIDI 48, 55, 60, 64 at velocity 64). Add `--dry-run` to inspect the bytes offline or `--compare` to repeat the chord with just OP2 raised from 61 to 77.

For another player, use `uv run python -m tools.fm1_organ --hold 180`. Wait at least eight seconds for the load, then start the player without a program change, e.g. `uv run engine.py --style eve --eve-program current --secs 120`. Stop it before the hold expires. The loader stays silent and restores program 0 on exit.

The [Deep organ drift profile](../research/eve-style-profile.md) suggests steady low harmonics. [DX7 algorithm 32](https://github.com/asb2m10/dexed/blob/master/Source/msfa/fm_core.cc#L60) (wire value 31) puts all six operators in parallel. From OP6 to OP1 the ratios are ½, 1, 1, 2, 3, 4. The doubled fundamental beats slightly against its neighbour. Feedback is zero. Rates 94 and 80 target a quick attack and release under DX7 conventions, with full sustain. FM1 rate direction still needs confirmation.

The loader writes [all 155 VCED bytes](../research/fm1-voice-map-sources.md) in address order as separate seven-byte messages, including the name `DEEP ORGAN`. It waits one second after the last write before playing. No bulk dump, mask or checksum. The panel ENV button may override the operator envelopes. The [BLE experiments](../research/fm1-live-edit-experiments.md) document a physical button only. No verified MIDI switch is available on this unit, so the loader leaves it alone.

Use `organ_edits()` after loading program 0 and before starting notes. Each [parameter change](../research/fm1-midi-protocol.md) edits RAM. The engine spaces messages by at least 35 ms. A program change discards edits and resets FX. Apply FX after program selection. On completion or Ctrl-C the engine releases notes, selects 1 then 0 and disables filter, reverb and delay. This discards earlier unsaved edits. If disconnected, reconnect and select 1 then 0 manually.

## Program 0 carrier check

Run with `--probe a` for OP5/OP4 (37/58) or `--probe b` for OP3/OP2 (79/100). Each group starts with the stored piano. With all six outputs zeroed, raise only the first candidate to 90 for a fresh note at +2 s, mute it, then raise only the second at +4 s. Every note is MIDI 60 at velocity 80 for 0.9 s. An audible solo indicates a carrier. Silence could also reflect the stored envelope. These results concern the stored algorithm only.

On 2026-12-18 both groups ran over BLE. TX logs confirm a minimum 35.04 ms gap and PC 1 then 0 after each group. The listener heard both references and none of the four solos (37, 58, 79, 100 at 90). **Carrier identification pending.** The [earlier tests](../research/fm1-engine-knobs.md) changed 16 and 121 individually within the piano mix. Neither was soloed. A muted carrier can hide a modulator, and a stored envelope or key scaling can hide a carrier.

The editor map gives output address `21 * (6 - op) + 16`. OP6 through OP1 use hex pairs `00 10`, `00 25`, `00 3A`, `00 4F`, `00 64`, `00 79` (high byte first, base 128). TX matches the map. The captured OP2 frame supports the encoding but cannot prove how this firmware renders it. No documented voice readback or operator switch mask is available.

OP1 retest sent over BLE, listening result pending. A, B and C started 2.998, 6.000 and 8.998 seconds after the reference. PC 1 then 0 followed. After a piano reference, mute all six and play fresh notes with OP1 alone at 90. A keeps the stored algorithm. B changes only algorithm 134 to 31 (`01 06 1F`). C keeps B and replaces OP1's envelope with rates 94/99/99/80 and levels 99/99/99/0. If C is silent, next isolate scaling and velocity sensitivity, then ratio tuning, then try a second operator with the same settings. Restore PC 1 then 0 after each batch.
