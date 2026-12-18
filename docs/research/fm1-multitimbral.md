# FM1 multitimbral and polyphony

Researched 2026-12-18. Status: concluded (static sources only, nothing sent to the device).

**Summary:** Stock V15 and earlier are not multitimbral: one patch, one note channel, 12 voices shared by all notes. Our unit shows V15 behaviour (the CC 0 to 23 effects map worked, which V16 removed). So on V15 a StoneAge arrangement can realistically use one instrument at a time, plus register tricks. Stock V16 (released 2026-10-21) adds eight parts, each with its own preset and MIDI channel, 20 voices shared, and one shared stereo FX chain. That makes three simultaneous instruments (bass, lead, percussion) realistic: three parts on channels 1 to 3, picked by Program Change per channel. Parts are set up on the device screen only, and custom voices written by param changes reach just one part. Upgrading to V16 is the real answer, and it carries its own risk and code changes.

**Question:** Can the FM1 play several different voices at once, and how fast can voices be switched live? Follows [fm1-midi-protocol.md](fm1-midi-protocol.md), [fm1-voice-map-sources.md](fm1-voice-map-sources.md) and [fm1-engine-knobs.md](fm1-engine-knobs.md).

**Constraints:** Read-only. No device tests. A fact that needs hardware gets one minimal check, listed below and not run.

**Assumptions:**
- Our unit is V15. Unconfirmed: the BLE handshake got no reply. Evidence for pre-V16: CC 0 to 23 worked on channel 2, and V16 notes say that map "is no longer active".
- Community hardware runs on V16 (editor repo, orange FM1) are accurate. Not independently repeated.

**Sources:**
- FM-1-RE `docs/io/04-synth-engine.md` (12 voices, allocation proven), `docs/io/05-midi.md` §4, §5.2 (note and CC channel filters, voice allocator).
- Editor research log `docs/fm1-research.md`, "M-VAVE's V16 stock firmware", and `docs/feature-backlog.md`, "Use V16's eight Voices", in https://github.com/benny-sparra/fm1-dx7-patch-importer; hardware runs `stock-v16-2026-10-25.md` and `stock-v16-voices-2026-10-26.md` there.
- MatrixSynth post on V16: https://www.matrixsynth.com/2026/10/m-vave-fm-1-official-v16-firmware.html
- Index: https://github.com/cicloid/awesome-fm-1 (V16 and DX747 entries).
- Not reachable: the M-VAVE forum release post (page renders empty without scripts) and the official MIDI control docx (not fetched). The manual was not found as text.

## Findings

| Question | V15 and earlier (our unit) | Stock V16 |
|---|---|---|
| Polyphony | 12 voices, round-robin allocator with steal (RE, high confidence) | 20 voices, dynamically shared by all parts (release notes via MatrixSynth and editor log) |
| Multitimbral | No. One note channel filter (`ENG+4781`), other channels dropped. One edit buffer, one patch for every note | Yes, eight parts. Each has its own preset, On/Off, MIDI receive channel (0 = All), level, pan, bend range, glide, fine tune (-100 to +100 cents) |
| Layers | Not without a second patch | Parts sharing a channel layer. Up to 8 sounds stacked, or 8 independent patches on separate channels (release notes) |
| Splits | None | None in stock. Not mentioned in any V16 source. Custom firmware DX747 advertises layers, splits and scenes (not evaluated) |
| Edit buffer scope | Global: a param write changes the next note-on for every note. `pc` reloads it from the stored preset | Per part preset. Param writes go to the part selected on the FM1 screen, and only while it listens on channel 1 or All |
| Program Change | Reloads the edit buffer, resets FX (our test) | Reaches only the part on its channel (hardware: parts on channels 1 to 8, each PC moved only its own part). A part on All takes every PC. A part switched Off ignores it |
| FX | CC 0 to 23 on channel 2, global, reset by `pc` | One shared stereo chain, CC 70 to 93 on Effect Ch. `pc` no longer changes it. Not per part |
| Per-part level | n/a | CC 7 is documented as volume on the parts' channels, CC 11 expression. Whether CC 7 or CC 10 addresses one part's saved setup or only a live mix is not established on hardware |
| Configure parts over MIDI | n/a | No. No known safe message sets a part's channel, On/Off or settings. `F0 22 24 36` sets Voice 2 only and is excluded. Setup is done on the FM1's Voice page |

### Why V15 is single-timbre

The RE shows one synth context with one 155-byte patch at `ENG+5608`. Note-on copies the patch into the voice at start (`dx7voice_state_copy`), so a sounding note keeps its sound while later notes use the new patch (confirmed by our live-edit test 4). Notes on other channels are dropped by the filter, so channels cannot select different patches.

### Time-sliced switching on V15 (not true multitimbral)

Because voices copy the patch at note-on, one could write or `pc` a different patch between notes, and earlier notes would keep ringing in their old timbre. Problems:
- A whole voice write takes about 5 s (155 writes at 35 ms), so it only works as a pre-roll, never between notes.
- `pc` is the only fast switch, and it switches among the 128 stored voices only. It also resets the effects, so FX CCs must be re-sent each time, and the shared effect chain makes bass and lead hit the same reverb and delay.
- Pitch bend, mod wheel, sustain and LFO controllers are global state, so held notes can follow them.
- `pc` latency has never been measured (see check 2).
Realistic use on V15: alternate instruments by section (bass phrase, then lead phrase), not at the same time. Percussion as a separate voice is not possible.

### Switching speed

- `pc`: a 2-byte message, so transport cost is tiny. Reload time from flash is unknown, and no source reports it. Our tests ran `pc` then a note with a gap of at least 35 ms by tool spacing, and it worked, but the gap was not varied.
- Whole-voice write: about 5 s over BLE at 35 ms spacing, hardware-confirmed on FM-1_089 and rechecked on FM-1_092. Use for setup between sections only.
- Is USB faster? No source measures it. The 35 ms spacing is the editor's own conservative choice for all transports, not a measured limit. BLE connection intervals of 7.5 to 15 ms are requested by the stock stack (RE, wiki), and USB-MIDI full speed moves a 7-byte message per 1 ms frame, so USB could plausibly sustain 5 to 10 ms spacing, which would cut the 155-write voice to about 1 s. This is a guess until check 4. Two cautions: the route lock (`ENG+837`) may drop BLE messages while USB is connected, so do not use both at once, and USB data flow must not be mixed with the Bank Export path.

### Percussion

No drum part or note-split exists in stock. Percussion on the FM1 means an FM voice on its own part (V16) with short envelopes, fixed-frequency operators (osc mode 1) and noise-like feedback. A sound with different pitches per note needs notes mapped to drum hits on the engine side, using one part.

## Conclusion

- **V15 (now):** one instrument at a time, up to 12 notes of polyphony. Do not plan simultaneous bass, lead and percussion.
- **V16:** three to four simultaneous instruments are realistic: bass on channel 1, lead on channel 2, percussion on channel 3, plus a pad on channel 4. Eight parts exist, but 20 voices are shared, so keep total simultaneous notes under about 16 to avoid stealing. Choose each instrument by Program Change on its channel, set once at the start of a section (PC only moves its own part). Use one shared FX chain, tuned to suit all parts.
- **Custom voices on V16:** a 155-write voice reaches only the part selected on screen and listening on channel 1 or All. So a generative engine cannot write a different custom voice to each part over MIDI. Use stored presets (loaded onto the FM1 beforehand via the editor or Bank Export route) and switch among them with PC.
- **Upgrade cost:** V16 changes the FX CC base from 0 to 70 and leaves FX out of `pc`. Our engine control code (effects on channel 2, CC 0 to 23, re-send after `pc`) must be updated. Flashing needs the recovery plan in [fm1-firmware-backup.md](fm1-firmware-backup.md) and [fm1-unbricker-audit.md](fm1-unbricker-audit.md). V16 firmware is a normal M-UPGRADE update, but back up first.
- **Alternative:** DX747 custom firmware (eight parts, layers, splits, scenes). Unevaluated, third-party, not recommended before V16 is tried.
- Confidence: high for V15 single-timbre and 12 voices (disassembly and our tests agree), medium-high for V16 parts (release notes plus hardware runs by another author), low for any timing number.

## Outcome

Informs the StoneAge arrangement plan and the decision whether to move the FM1 to V16. No decision recorded yet. Ask the user first before any firmware update.

## Hardware checks (minimal, each one variable, none run)

1. **Which firmware is this?** Read the FM1's screen: GLOBE page shows one MIDI channel setting on V15, and Voice pages (each with a channel) on V16. No MIDI sent. Replaces the handshake, which gave no BLE reply.
2. **`pc` latency (V15 and V16):** play a held note, then `pc` to a different voice and `note` after a varied gap (0, 20, 50, 100, 200 ms), record audio, and find the shortest gap where the new voice is heard from the first note. Repeat over BLE and USB.
3. **V15 time-slice:** hold a long note on voice A (`pc 0`), `pc 1`, play a second note. Pass if the first note keeps its timbre to the end. Also note whether FX reset audibly cuts the first note's tail.
4. **USB vs BLE write rate:** send the 155-write voice (name last, e.g. a distinct name) at 35, 10 and 5 ms spacing, one transport at a time, with the other unplugged. Pass if the whole name and sound appear, and record the drop rate.
5. **V16 only, after upgrade:** set parts 1 to 3 to channels 1 to 3, `pc` each to a different preset, play all three at once, then play more than 20 notes to hear voice stealing. Then send CC 7 on channel 2 only and check that only part 2's level changes live.
