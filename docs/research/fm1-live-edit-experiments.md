# FM1 live edit experiments

Researched 2026-12-18. Status: concluded (first round, BLE only, version unconfirmed).

**Summary:** Over BLE, DX7-style param changes `F0 43 10 <hi> <lo> <val> F7` reach the FM1 and change the sound of the next note: transpose (addr 144) and algorithm (addr 134) were clearly audible. A held note does not change, only notes started after the write. `pc` reloads the edit buffer, so `pc 1` then `pc 0` restores the original sound and no power cycle was needed. Program 1 is not affected by edits made on program 0. OP1 output level (addr 121) and OP1 attack rate (addr 105) had no audible effect, even after the user enabled the envelope button. The identity handshake got no reply over BLE, so the firmware version is unknown.

**Question:** Do live param edits work on real hardware over BLE, when do they take effect, and how do we get back to the stored sound? Follows [fm1-midi-protocol.md](fm1-midi-protocol.md).

**Constraints:** Only `uv run fm1.py`, no `--force`. Only the identity handshake and `F0 43 10 00 <addr> <val> F7` style param changes with addr <= 154 (addr 134 and 144 use hi byte `01`). Note 60, program 0 and 1, channel 1. Results are the user's ear, no audio capture.

**Assumptions:** Unit is V15 (unverified). Address map from the protocol doc. DX7 rate semantics (99 fastest) were assumed at first; the user says on the FM1 attack 0 is instant and 99 slow, unverified.

**Findings:**

| # | Command (TX) | RX | User heard |
|---|---|---|---|
| 1 | `send F0 00 32 45 00 00 00 40 7F F7` (tail 2 s) | none | n/a, no reply over BLE, name/version not decoded |
| 2 | `pc 0`, `note 60 --dur 2` | none | baseline: bright, electric-piano-like, normal volume, no effects |
| 3a | `F0 43 10 00 79 00 F7` (OP1 level 0), note | none | no change |
| 3b | `F0 43 10 00 79 63 F7` (OP1 level 99), note | none | no change |
| 3c | `F0 43 10 00 69 00 F7` (OP1 attack 0), note 4 s | none | no change (user: 0 should be instant on FM1) |
| 3d | `F0 43 10 00 69 63 F7` (OP1 attack 99), note 4 s | none | no change, still instant |
| 3e | `F0 43 10 01 10 24 F7` (transpose 36), note | none | pitch up, audible |
| 3f | `F0 43 10 01 10 18 F7` (transpose 24), note | none | pitch back to original |
| 3g | user pressed the FM1 envelope (env) button, then `F0 43 10 00 79 00 F7`, note | none | no change; A/B against `pc 0` note: "similar" |
| 3h | `F0 43 10 01 06 1F F7` (algorithm 31), note | none | large timbre change |
| 5a | with edits in place (OP1 0, attack 99, alg 31): `pc 1`, `pc 0`, note | none | original piano is back |
| 5b | `F0 43 10 01 06 1F F7`, `pc 1`, note | none | organ |
| 5c | control, no edit: `pc 0`, `pc 1`, note | none | same organ; A/B side by side identical, so program 1 is natively an organ and the edit did not carry over |
| 4 | `pc 0`, `note 60 --dur 4`, 1.5 s later `F0 43 10 01 06 1F F7`, then fresh `note 60` | none | held note unchanged to the end; only the fresh note changed |
| 6 | `pc 1`, `pc 0`, note | none | original piano restored. No power cycle needed |

All RX columns are empty: the FM1 sent nothing back for any message (raw log in `logs/midi.jsonl`, not tracked). Messages were spaced at least 35 ms by the tool (`--gap-ms`).

**Conclusion:**
- Live param writes over BLE work (transpose, algorithm). Confidence high for those two params, one trial each plus a restore.
- Edits apply at note-on: a sounding note is not altered. For generative playing, send the edit before the note.
- `pc` reloads the program into the edit buffer, so `pc X` then `pc Y` is a reliable restore. Edits on program 0 did not leak into program 1 after a `pc`. The earlier "edit hit all presets" symptom is not reproduced with single param writes.
- OP1 output level and OP1 attack rate showed no audible effect in this unit and program, with or without the env button. Not explained: OP1 may be inaudible in program 0's algorithm, the FM1 may map those params differently, or the writes were ignored. Untested: an address that is certain to be audible in that algorithm, e.g. other operators' levels, or the same write on a program with a known algorithm. Do not conclude that operator params do not work.
- The user observed that the envelope needed enabling with a front panel button, which is not a MIDI action. Relevant to later tests.
- Firmware version unknown: no handshake reply over BLE (one send, 2 s listen).
- Not tested: edits while the FM1 is in other modes, FX CCs, rapid repeated edits.

**Outcome:** Informs the engine control layer: write params before note-on, restore with `pc`. Next experiments: operator level on each operator, feedback (addr 135), and FX CCs, one variable at a time.
