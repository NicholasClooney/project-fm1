# FM1 drawbar organ

Run `uv run python -m tools.fm1_organ` from the repo root with the BLE port free. Start at low speaker volume. Allow about five seconds for loading, then listen for a low D, fifth and octave sustained together. Add `--dry-run` to inspect the bytes offline or `--compare` to repeat the chord with just OP2 raised from 61 to 77.

For another player, use `uv run python -m tools.fm1_organ --hold 180`. Wait at least six seconds for the load, then start the player without a program change, e.g. `uv run engine.py --style eve --eve-program current --secs 120`. Stop it before the hold expires. The loader stays silent and restores program 0 on exit.

The [Deep organ drift profile](../research/eve-style-profile.md) suggests steady low harmonics. This prototype assumes DX7 algorithm 32 (wire value 31) puts all operators in parallel. From OP6 to OP1 the ratios are ½, 1, 1, 2, 3, 4. The doubled fundamental beats slightly against its neighbour. Feedback is zero. Rates 94 and 80 target a quick attack and release under DX7 conventions, with full sustain. FM1 rate direction still needs confirmation.

Use `organ_edits()` after loading program 0 and before starting notes. Each [parameter change](../research/fm1-midi-protocol.md) edits RAM. The engine spaces messages by at least 35 ms. A program change discards edits and resets FX. Apply FX after program selection. On completion or Ctrl-C the engine releases notes, selects 1 then 0 and disables filter, reverb and delay. This discards earlier unsaved edits. If disconnected, reconnect and select 1 then 0 manually.

## Program 0 carrier check

Run with `--probe a` for OP5/OP4 (37/58) or `--probe b` for OP3/OP2 (79/100). Each group starts with the stored piano. With all six outputs zeroed, raise only the first candidate to 90 for a fresh note at +2 s, mute it, then raise only the second at +4 s. Every note is MIDI 60 at velocity 80 for 0.9 s. An audible solo indicates a carrier. Silence could also reflect the stored envelope. These results concern the stored algorithm only.

On 2026-12-18 both groups ran over BLE. TX logs confirm a minimum 35.04 ms gap and PC 1 then 0 after each group. Listening results pending. The [earlier all-muted test](../research/fm1-engine-knobs.md) alone cannot identify the carriers.
