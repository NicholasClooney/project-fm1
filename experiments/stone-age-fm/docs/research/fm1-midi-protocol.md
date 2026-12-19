# FM1 MIDI protocol (stock firmware, live control)

Researched 2026-12-18. Status: concluded (static sources only, nothing sent to the device).

**Summary:** The stock firmware takes live voice edits as DX7 parameter changes `F0 43 10 <addr hi> <addr lo> <value> F7` (address = hi*128+lo, 0 to 154, written straight into a RAM edit buffer). Effects take CC 0 to 23 on the effects channel (default 2) on V15 and earlier. No NRPN. Nothing in the sources requires an init, select or commit message, so intermittent edits are probably a firmware behaviour (voices read the buffer at note-on), not a missing handshake. The only read-only query is the identity handshake `F0 00 32 45 00 00 00 40 7F F7`. Section 3 is a blacklist of messages to never send, including the "soft key" that the firmware backup doc currently recommends.

**Question:** What exact SysEx/CC does the stock FM1 parse for live parameter and FX changes, what must never be sent, and what are safe next experiments?

**Constraints:** Stock firmware (likely V15, unconfirmed), BLE MIDI from macOS (Chrome Web MIDI). Device is the only one we have, so no flashing and no guessed commands.

**Assumptions:**
- Our unit runs V15 (editor firmware gating treats `FM-1_NNN` with NNN <= 19 as stock "mvave"; V16+ differs, see 2.4). Unverified until the handshake reply is read.
- FM-1-RE's disassembly was of V13/V14 images. V15 is assumed to behave the same for the MIDI handler. Not checked.
- The editor's behaviour is evidence of what works on hardware, but the editor author's claims about "edit buffer" are not independently verified.

**Sources:**
- FM-1-RE: `docs/io/05-midi.md` (cloned `https://github.com/AL-255/FM-1-RE`, read only), also `docs/io/10-bluetooth.md`, `docs/io/11-ota-protocol.md`.
- Wiki: https://fm1-dev.github.io/wiki/MIDI-and-USB.html and .../Bluetooth-and-WiFi.html.
- Editor: https://fm1-editor.com/ bundle `assets/index-L5HkxOF0.js` (about 574 KB, minified; offsets below are character offsets into that file).

## Findings

### 1. Live parameter change format

Wire format (editor, offset ~330800: `Uint8Array.from([16, floor(p/128), p%128, value])` sent with manufacturer ID 67):

```
F0 43 10 <hi> <lo> <value> F7        address p = hi*128 + lo
```

- Firmware side (FM-1-RE 05-midi.md §5.1, `midi_message_handler` `0x02023EA0`): 7-byte frame, byte 2 must be exactly `0x10` (any MIDI channel, so the note channel setting does not matter), `addr = (b3<<7)+b4`, `b[ENG+5608+addr] = b5`, then sets dirty flags `b[ENG+268] = b[ENG+292] = 1`. No range check on `addr` or `value` is documented in the RE, so out-of-range values are risky. The editor clamps both.
- The wiki labels the same bytes `gg pp vv` and `pp qq vv`, same maths.
- Address map (editor `on`/`cn`/`ln` tables, offset ~316000; matches the 155-byte DX7 VCED edit buffer):
  - 0 to 125: six operator blocks of 21 bytes. Block order is OP6 first, OP1 last (addr 0 to 20 = OP6, 105 to 125 = OP1).
  - Per-operator offsets: 0 to 3 EG rates 1 to 4, 4 to 7 EG levels 1 to 4, 8 breakpoint, 9 left depth, 10 right depth, 11 left curve (0 to 3), 12 right curve (0 to 3), 13 rate scaling (0 to 7), 14 amp mod sens (0 to 3), 15 velocity sens (0 to 7), 16 output level (0 to 99), 17 osc mode (0 ratio, 1 fixed), 18 coarse (0 to 31), 19 fine (0 to 99), 20 detune (0 to 14, centre 7).
  - 126 to 133 pitch EG rates 1 to 4 and levels 1 to 4 (0 to 99); 134 algorithm (0 to 31, zero-based); 135 feedback (0 to 7); 136 osc sync (0/1); 137 LFO speed, 138 LFO delay, 139 LFO pitch mod depth, 140 LFO amp mod depth (0 to 99); 141 LFO key sync (0/1); 142 LFO wave (0 to 5); 143 pitch mod sensitivity (0 to 7); 144 transpose (0 to 48, 24 = C3).
  - 145 to 154: voice name, ten ASCII bytes (0 to 127).
  - Values are the raw DX7 stored values, 7-bit clean (<= 127).
- Decoding the message we already captured, `F0 43 10 00 64 35 F7`: addr 100 = block 4 (OP2), offset 16 (output level), value 53. So the guess "OP2 output level = 53" is right.
- Addresses above 127 need the high byte: addr 145 = `01 11`. No value in 0 to 154 needs more than 2 address bytes.
- Editor pacing: its transfer queue enforces a minimum 35 ms between messages (offset ~337150, `new vi({minimumIntervalMs:35})`) and coalesces repeated edits of the same parameter.

### 2. Init, commit, and why edits are intermittent or global

2.1 **No init/commit in any source.** Neither the RE nor the editor sends an init, edit-buffer select, refresh or commit before a parameter change. The editor only sends the identity handshake on connect (see 6), and for patches `F0 43 10 ...` one parameter at a time. The RE shows the write is immediate into RAM. "Save" is a manual action on the device ("Hold SAVE on the FM1", editor text), not a MIDI message the editor uses on stock firmware.

2.2 **Why intermittent (hypotheses, none verified on hardware):**
- Voices copy the patch state at note-on (`dx7voice_state_copy` `0x0201F368`, RE 05-midi.md §4). A held or already-sounding note will not change, and a note started before the write keeps the old values. This fits "changed sound only sometimes".
- Output level of one operator only matters if that operator is a carrier or modulator audible in the current algorithm. OP2 at a given algorithm can be inaudible or subtle. Test with a larger change (carrier level 99 to 0) before concluding an edit failed.
- Multiple input routes (USB, BLE, DIN) are arbitrated by a route lock (`b[ENG+837]`, RE §2.1). If the FM1 also has USB-MIDI connected, messages from the other route may be dropped or locked out. Test with USB data disconnected (power only).
- The BLE parser reassembles SysEx across packets (RE 10-bluetooth.md). A SysEx whose end timestamp or split is odd, or messages sent faster than the task drains the ring, could be dropped. Ring size is not documented. Keep to 35 ms or more between messages.
- Channel: parameter changes ignore channel, but notes and CC need the matching channel (note channel filter `ENG+4781`, CC channel filter `ENG+4782`). Notes working means the note channel is right; CC needs channel 2 by default.

2.3 **Why one edit could hit all presets (hypotheses):**
- The parameter change writes to the single live edit buffer (`ENG+5608`), not to a preset slot, so it is "global" until something reloads a preset into it. Program Change only sets `ctx+84` and calls `dx7_mod_update` (RE §4); the RE does not show it reloading the whole 155-byte buffer from flash. If so, a PC to the same program (or a program not reloaded) would not restore, and a power cycle (RAM cleared, flash reloaded) would. Try PC to a different program and back before concluding the edit is permanent.
- On V15 and earlier, effects are per-preset in the editor's model (`presetEffects` for firmware before 16) but the effects chain is driven by CC 0 to 23 into one live unit. An FX CC edit therefore likely stays across program changes until a preset load overwrites it.
- We do not know exactly what the hooked editor sent when the global change happened. Capture its full MIDI log next time (it keeps one, 50 entries).
- Counter-evidence to watch: the RE says a single-voice dump runs `dx7voice_pack_store` which "writes flash" (see 3). If our "edit affected all presets" came from a dump or bank send and not a parameter change, flash was written. A power cycle restoring everything argues against a flash write.

2.4 **Version differences (editor capability table, offset ~323000):** from V16 the editor expects multitimbral parts, selected-voice edits, shared effects and effect CC base 70 (CC 70 to 93). Up to V15, effects use CC 0 to 23. Our V15 assumption means use CC 0 to 23.

### 3. Blacklist: never send

| Message | Effect | Source |
|---|---|---|
| `F0 22 24 35 7D F7` | "Soft key": writes `usb_update_mode` and resets into ROM download mode | wiki MIDI-and-USB |
| `F0 22 24 35 7F F7` | Starts an M-UPGRADE firmware update session | wiki, RE 11-ota-protocol.md |
| Anything starting `F0 00 32 45 ...` other than the exact handshake in 6 | Update channel (header `00 59 ...` read/write framing, flash addresses) | RE 11 |
| `F0 35 59 ...` and `00 59` syscmd frames (cmds 17 to 48, esp. 33 to 36, 48) | Vendor syscmd; 34, 48 are write-shaped, RE says guessed requests must not go to the only recoverable device | RE 05 §2.1/5.4, RE 11 |
| `F0 43 0n 09 20 00 <4096 B> <cksum> F7` (32-voice bank dump) | Loads a bank; sets bank-loaded flag, notifies storage slots, can replace all presets | RE 05 §5.1, editor `Kn` |
| `F0 43 0n 00 01 1B <155 B> <cksum> F7` (single voice dump) | RE: `dx7voice_pack_store` writes flash. Editor claims it only goes to the edit buffer on stock firmware ("Hold SAVE to store"). Conflict, treat as a write | RE 05 §5.1 vs editor offset ~342700 |
| DX7 dump requests (`F0 43 2n ...`) and any other untested `F0 43` form | Not documented, unknown behaviour | none |
| Param change with addr >= 155 or value over the table max | Unchecked write into engine RAM past the edit buffer (RE shows no clamp) | RE 05 §5.1 |

No factory-reset message exists in any source. The firmware backup doc (`fm1-firmware-backup.md`) lists the soft key as a backup route: that command resets the device into a download mode, so do it only deliberately and with a recovery plan, never as part of an experiment.

### 4. BLE limits

- Transport: BLE-MIDI notifications and write-without-response on handle `0x72` (RE 10 §4, wiki). RX path strips Apple BLE-MIDI timestamp framing and reassembles SysEx up to `F7`.
- MTU: RE says the stock stack negotiates up to 517; the wiki lists 247 for the independent stack, nothing for stock. A 7-byte param change fits any MTU (default 23 payload 20), so chunking is not needed.
- Connection interval: stock default range 33.75 to 410 ms, the app requests the fast end (RE). Emulator traces of V15 show 7.5 to 15 ms requests (wiki). Latency is unmeasured by anyone.
- Documented SysEx staging sizes: vendor staging 254 B, single voice dump 158 B, bank 4098 B. No rate limit is documented; the editor's 35 ms spacing is the only practical number we have. Use it as a floor.
- One BLE link at a time. A computer cannot connect while another device holds it.
- No Windows/Android reports, irrelevant to us on macOS.

### 5. CC and NRPN alternatives

- **NRPN: none** on stock firmware.
- **Effects channel CC 0 to 23** (default channel 2, RE 05 §7; editor `ai()`, offset ~330900: `[0xB0|(ch-1), cc, value]`). Six slots of four CCs, group = cc>>2, controls by cc&3 (RE). Editor map (CC = index):

| CC | Effect | max |
|---|---|---|
| 0 to 3 | Filter: enable (0/1), type (0 low, 1 band, 2 high), cutoff (0 to 107), resonance (0 to 10) | |
| 4 to 7 | Reverb: enable, space (0 room, 1 hall, 2 plate), decay (0 to 100), mix (0 to 100) | |
| 8 to 11 | Delay: enable, decay, rate, mix (0 to 100) | |
| 12 to 15 | Distortion: enable, gain, tone, level (0 to 100) | |
| 16 to 19 | Chorus: enable, frequency, depth, mix (0 to 100) | |
| 20 to 23 | Phaser: enable, frequency, depth, mix (0 to 100) | |

- Out-of-range values are rejected by the editor, so assume the firmware may not clamp (not documented either way).
- Note channel also takes CC1 and CC64, pitch bend, channel aftertouch, Program Change 0 to 127 (voices 1 to 128). On the effects channel CC1 selects filter type, so do not send mod wheel there.
- Other documented live inputs: MIDI clock (F8, FA, FB, FC; no SPP).
- Caveat: RE §7 notes the CC slot dispatch table is not fully understood ("verify on target"). Treat the editor's CC map as the reliable one since it was built against hardware.

### 6. Reading firmware version / current voice

- **Identity handshake (read-only in practice):** send `F0 00 32 45 00 00 00 40 7F F7`. The device replies with a 41-byte SysEx `F0 00 32 45 58 ... F7` (34 decoded bytes after 7-to-8 unpacking, LSB-first). Decoded bytes start `00 59 11`, then a 3-byte length `1B 00 00` (=27), the name string at decoded bytes 6 to 32, zero padded, e.g. `FM-1_015`. Editor parser: offset ~326300 (`Ar`), classifier `Mr`. Rule: `FM-1_NNN` with NNN <= 19 is stock M-VAVE; 700 to 799 and 900 mean other firmwares.
- The editor sends this up to 3 times, 1 s apart, on every connect. It is the first step of the OTA flow but alone only asks for identity; the upgrade command is a separate message. Stock firmware answers only parameter ID `0x40` (wiki). Whether it answers over BLE (the RE documents the syscmd transport path via event `0x72` with `00 59` header) is unconfirmed, it was designed for USB. Still the lowest-risk version probe available.
- **Dumping the current voice:** no read-back exists for the edit buffer in any source (no DX7 dump request handler in RE). The device sends nothing unprompted. Treat the edit buffer as write-only.
- **Reading the actual sound:** use audio capture of the output to verify an edit (record before/after).

## Conclusion

- Live timbre control: use parameter changes with addresses from the table above; effects via CC 0 to 23 on channel 2. Confidence high for format (RE disassembly and editor agree), medium for V15 specifics.
- Intermittency and the global effect are unexplained by anything in the sources. Best guesses: note-on-time voice copy, an unaudible carrier choice, the route lock when USB is also attached, edits living in a shared edit buffer that PC may not reload. All need the experiments below.
- Unknown: V15 handler differences from V13/V14, BLE ring size, whether Program Change reloads the edit buffer, whether FM1 answers the handshake over BLE, whether single-voice dump writes flash.
- Assumptions that would change the conclusion: if the unit is not V15, the effect CC base becomes 70 on V16+.

## Outcome

Informs the engine's control layer (see `docs/product/ideas.md` for the generative-engine idea). No decision recorded yet.

## Safe experiments, ordered, one variable each

Each step: record device state and audio before, send one thing, record after, power cycle if state looks sticky. Keep a recovery note: power cycle reverts RAM edits.

1. **Unplug USB data, keep BLE only** (power from the wall/battery). Repeat the known OP2 edit with a sustained note started after the write. Tests the route-lock hypothesis. Nothing new sent.
2. **Re-send the known message** `F0 43 10 00 64 35 F7` three times with 100 ms gaps, then play a fresh note each time. Variable: whether a new note after the write hears it.
3. **Large audible change:** pick the carrier, or the highest-level operator for the current algorithm, and sweep output level 99, 0, 99 (addr = block*21 + 16, remembering OP1 = block 5 = addr 121). Variable: audibility, one parameter.
4. **Program Change restore test:** after step 3 leaves a modified edit, send PC to a different program, then back. Variable: does PC reload the edit buffer. Power cycle if it sticks.
5. **Spacing test:** send the same value pair at 35 ms, then 10 ms intervals, 20 messages each. Variable: BLE drop rate. Compare to the editor's 35 ms.
6. **FX CC test on channel 2:** CC 2 (filter cutoff) from 107 down to 60 with a held note. Variable: does it apply live, and does it persist across a Program Change. Keep reverb, delay and distortion enables (CC 4, 8, 12) untouched.
7. **Version probe:** send only `F0 00 32 45 00 00 00 40 7F F7` once and read the reply (no other `F0 00 32 45` bytes). Decode and record the name string. Use a tool that logs the raw bytes. If no reply over BLE, stop.
8. **Hold off:** voice and bank dumps, anything on the blacklist, until a flash backup exists and the dump-writes-flash conflict is settled.
