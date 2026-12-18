# FM1 engine control knobs

Researched 2026-12-18. Status: concluded (partial, user stopped early).

**Summary:** For a slow generative engine, the FX CCs on channel 2 are the reliable knobs: filter cutoff (CC 2), reverb (CC 4 to 7) and delay (CC 8 to 11) were all clearly audible. The delay mix applied to a held note in real time. `pc` resets effects, so re-send them after every program change. SysEx operator levels do work (all six at 0 silenced the note) but only addr 37, 58, 79 or 100 can be audible in program 0, and which one is a carrier was not pinned down. Feedback (135) 0 vs 7 was inaudible.

**Question:** Which few live controls can an ambient engine turn slowly for brightness, space and movement? Follows [fm1-live-edit-experiments.md](fm1-live-edit-experiments.md).

**Constraints:** Only `uv run fm1.py`, no `--force`, SysEx param changes with addr <= 154, BLE, program 0, note 60 channel 1, effects on channel 2 with base CC 0 (V15 map worked, so no need for base 70). Results are the user's ear.

**Assumptions:** Unit is V15 (still unconfirmed, but the CC 0 map worked). Program 0 only. Held-note test used one note.

**Findings:**

| Control | Message | Range | Audible effect | Real-time on held note | Survives `pc` |
|---|---|---|---|---|---|
| Filter enable, type | CC 0 = 1, CC 1 = 0 (low pass), ch 2 | 0/1, 0 to 2 | needed for cutoff to act | n/a | probably no |
| Filter cutoff | CC 2 (0 to 107), ch 2 | 0 dark, 107 open | clearly darker at 0 vs 107; 30 was too subtle | n | unclear (first try bright, later tries inconclusive; assume reset) |
| Reverb | CC 4 = 1, CC 5 = 2 (plate), CC 6 = 100 decay, CC 7 = 100 mix | 0 to 100 | long wash tail, very clear | not tested | not tested, assume reset |
| Delay | CC 8 = 1, CC 9 = 80 decay, CC 10 = 50 rate, CC 11 mix | 0 to 100 | clear repeating echoes at mix 100 | y (mix 0 to 100 during a held note produced echoes after release) | n (echo gone after `pc 1`, `pc 0`) |
| Feedback | `F0 43 10 01 07 <0..7> F7` (addr 135) | 0 to 7 | none heard at 0 vs 7 on program 0 | n (SysEx is note-on only) | n (`pc` reloads) |
| Operator level | `F0 43 10 00 <addr> <0..99> F7`, addr 16, 37, 58, 79, 100, 121 | 0 to 99 | all six at 0: note went quiet or vanished. addr 16 at 0 alone: no change. addr 121 alone: no change (earlier doc) | n | n |

**Notes for agents:**
- Send each CC as its own `uv run fm1.py cc <n> <v> --ch 2` call. A shell loop with `"4 1"` as one argument failed twice and sent nothing, and the silent failure produced a wrong "no difference" answer. Check for `B1 ..` in the TX lines.
- Use extreme values when testing by ear. Cutoff 30 on a piano was ambiguous.
- Unknown: reverb and filter persistence across `pc`; reverb real-time; which of addr 37, 58, 79, 100 are carriers in program 0 (so which is the brightness modulator); whether feedback matters on another algorithm or program.

**Conclusion:** Build brightness on filter cutoff (CC 2), space on reverb mix (CC 7) and delay mix (CC 11), movement on delay rate/decay. Send them on channel 2 after every `pc`. Confidence high that they are audible, medium on real-time for anything but delay mix. Brightness via a modulator operator level is still open: SysEx level edits work but apply at note-on and the operator to use is not identified.

**Outcome:** Informs the engine control layer. Next: test addr 37, 58, 79, 100 one at a time, and filter and reverb live behaviour.
