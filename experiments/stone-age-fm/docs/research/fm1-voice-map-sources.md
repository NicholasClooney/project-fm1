# FM1 voice map sources

Researched 2026-12-18. Status: concluded (sources only, nothing sent to the device).

**Summary:** Three independent sources agree that the FM1 edit buffer is the plain 155-byte DX7 VCED voice, and our address map in [fm1-midi-protocol.md](fm1-midi-protocol.md) already matches it: operator 6 first, operator 1 last, 21 bytes each, algorithm at 134 (zero-based), no per-operator enable byte and no checksum on `F0 43 10 hi lo val F7`. The one working whole-voice path that is non-permanent on V15 is the same 155 single param writes at 35 ms spacing (about 5 s), hardware-confirmed on a related firmware. A single-voice dump is documented too but may write flash on newer firmware, so we do not use it. The silent OP1 level and attack writes are probably the cause of the "envelope" front-panel button (an ADSR override), not a wrong address.

**Question:** What is the verified FM1 edit-buffer layout from working code, and can a whole voice be written safely? Follows [fm1-live-edit-experiments.md](fm1-live-edit-experiments.md) and [fm1-engine-knobs.md](fm1-engine-knobs.md).

**Constraints:** Documented, non-permanent writes only. No unknown SysEx. Read-only research (repos cloned shallow into a scratch directory, nothing run).

**Assumptions:** Our unit is V15 (still unconfirmed). The editor repo's hardware runs were mostly on V16, V12 and FM-1+VA firmwares, so each claim below says which.

**Sources:**
- Editor and research log (best source): https://github.com/benny-sparra/fm1-dx7-patch-importer, `docs/fm1-research.md` (cited by section below), live at https://fm1-editor.com/.
- Official open firmware and workbench: https://github.com/m-vave/fm1_open (`sdk/Update.html.in`, `WebUpdate.js`, `app/transfer.c`, `web/engine/sound.c`).
- Disassembly: https://github.com/AL-255/FM-1-RE (`docs/io/05-midi.md`), already used in the protocol doc.
- Index of everything else: https://github.com/cicloid/awesome-fm-1. Forum: https://www.elektronauts.com/t/m-vave-fm-1/252170 (post quoting `F0 43 10 pp qq vv F7`, not read in full).
- Official MIDI control reference (docx, not fetched): https://yms-file-store.oss-cn-hongkong.aliyuncs.com/software/releaseNote/firmware/FM-1%20MIDI%20EN.docx

## Findings

### Known good (two or more sources, or hardware)

| Fact | Evidence |
|---|---|
| Edit buffer is the 155-byte DX7 VCED voice, byte for byte, `data[0..154]` | editor `voiceFile` builds `F0 43 0n 00 01 1B <patch[0..154]> <cksum> F7`; fm1_open `sound.c:1703`; confirmed with FM-1-RE |
| Six operator blocks of 21 bytes, **operator 6 first, operator 1 last** (OP1 = addr 105 to 125) | fm1_open `instrument.h:106`, editor research table (rows 0 to 125), our protocol doc |
| Per-op offsets: 0 to 3 EG rates, 4 to 7 EG levels, 8 break point, 9 left depth, 10 right depth, 11 left curve, 12 right curve, 13 rate scaling, 14 amp mod sens, 15 key velocity sens, 16 output level, 17 mode, 18 coarse, 19 fine, 20 detune | `fm_limit` ranges in `sound.c:1279-1289`: 99 x11, then 3,3,7,3,7,99,1,31,99,14 |
| 126 to 133 pitch EG, **134 algorithm 0 to 31 (zero-based, algorithm N is N-1)**, 135 feedback, 136 osc key sync, 137 to 140 LFO speed/delay/pitch/amp, 141 LFO sync, 142 LFO wave, 143 LFO pitch sens, 144 transpose 0 to 48, 145 to 154 name | same table; `app/presets.c:153-158` names `p[134]`, `p[135]`, `p[144]` |
| Param change is `F0 43 10 <hi> <lo> <val> F7`, addr = hi*128+lo, no checksum, no channel | editor, FM-1-RE, forum post; V16 firmware reading and emulator run: addr must be < 156 |
| Single param writes use the same header at every address (global ones just use `hi = 01`). No second header | editor sends all 155 parameters this way |
| Edit buffer writes are not stored: algorithm and a name char changed RAM only, no flash write, and a preset change restores the stored preset | editor emulator run on V16 (fm1-research.md ~line 1003); FM-1_089 hardware "discarded by a preset change" (~line 204) |
| Applies at the next note-on, a sounding note does not change | matches our experiment 4 and editor research (note reads the buffer as it starts) |
| FX controllers are separate live state and survive until a power cycle (V16 note); on V15 they were reset by `pc` in our test | editor 2026-10-23 hardware run on V16, our [engine knobs](fm1-engine-knobs.md) on V15 |

### Whole-voice write

- **155 single param writes, back to back or 35 ms apart.** The editor sends every non-M-VAVE firmware its patch this way. Hardware: FM-1_089, 2026-09-29, "plays as the whole patch, name included, about five seconds after the click" (35 ms spacing), discarded by a preset change; stored identically with SAVE; rechecked on FM-1_092. This is the non-permanent whole-voice route. Order does not matter, but write algorithm and operator levels before the first note and wait for the last message. fm1-research.md ~lines 185 to 210.
- **Single-voice dump `F0 43 0n 00 01 1B <155> <cksum> F7`** (checksum `(-sum) & 0x7F` over the 155 bytes, only 7-bit data, 163 bytes total). Hardware-confirmed on V12 (2026-10-16) and the editor sends it to stock M-VAVE firmware. On V16 the emulator shows it writes flash and it needs a gate flag; on V16 hardware (2026-10-25 run) it reached the edit buffer and the unsaved `*` marker showed. Conflicts with FM-1-RE (`dx7voice_pack_store` writes flash). **We do not use it.** It also sets the editor's operator-enable byte to 63.
- **Operator enable mask:** not in bytes 0 to 154. The editor model has byte 155 (`bit 5 = operator 1 ... bit 0 = operator 6`, 0 to 63, "rebuilt on load") and the preset record has `controls.operators` (bit set switches an operator off). Neither is reachable by a param change (addr >= 156 is dropped). So there is nothing to set and nothing to forget for param writes.
- **Checksum:** none for param changes. Dumps use `(-sum) & 0x7F`.

### Likely cause of the silent OP1 level and attack writes

- The firmware has an **ADSR override** (`controls.envelope`, attack/decay/sustain/release 0 to 100, `controls.enabled` byte). The preset saves Envelope On as record byte 53 bit 6 (FM-1_092 and later). When it is on, the panel envelope, not the voice's EG rates, shapes the note, so attack writes (addr 105 to 108) would be inaudible. That fits "attack 0 and 99 both instant" and the user having to press the env button. Not verified on our unit.
- OP1 level (addr 121) silent can be plain DX7 behaviour: in the editor's CC 74 test on algorithm 16, modulator levels OP2 to OP6 scaled the sound and OP1 did not, so OP1 is a carrier there and its level moves loudness only. Our test never established program 0's algorithm. Earlier test: addr 16, 37, 58, 79, 100 and 121 all at 0 silenced the note, so addresses in that range do reach operators.
- Refused, not clamped: on V16 a value over a parameter's limit leaves the old value (all 145 limited parameters tested in the emulator). Keep values in the DX7 ranges.

### Unverified

- Which of addr 37, 58, 79, 100 are carriers in program 0, and program 0's algorithm. Needs an `algorithm` write to a known value (for instance 31 gave a big change before) and then per-operator level sweeps.
- V15 handler details (checked V13/V14 disassembly and V16 emulator, not V15).
- Whether the V15 firmware has the envelope override at all (FM-1_092 notes mention it, V15 may differ).
- Read-back of the edit buffer: none on V15. V16 has a documented read (object 5) but it is a `00 59` syscmd, which is on our blacklist.

### Failed / not usable

- FM-1+VA firmware (`FM-1_089` and above numbering) and FM-1 Open sound engines: DX7 parameter changes "do nothing" on some of them. Not our firmware.
- A 32-voice bank dump (`F0 43 0n 09 20 00`): V16 hardware (2026-10-25) stores it at once into a bank with no confirmation, survives power cycle. Never send.
- No source documents any other single-parameter header. No source documents an operator enable param change.

## Conclusion

The address map we already use is right; nothing in the sources changes op order, offsets or algorithm numbering. Confidence high for the table (four sources agree), medium for V15 specifics. A voice can be written whole by 155 param writes (about 5 s at 35 ms), which is the only non-permanent whole-voice route with hardware evidence. For brightness by operator level, first fix the algorithm with an explicit write, and expect the envelope override to hide attack changes.

## Outcome

Informs M14 voice writing. Next experiment, one variable at a time: write a full known voice (algorithm 31 all-carrier, or a chosen algorithm, all six OP levels 99) as 155 param writes at 35 ms, wait 6 s, play a note, then `pc` away and back. If that sounds right, sweep one operator level at a time on a chosen algorithm.
