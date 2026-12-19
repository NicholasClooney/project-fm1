# FM1 custom firmware

Researched 2026-12-18. Status: concluded (desk research only; nothing flashed, no device touched).

**Summary:** Community firmware exists in volume (about 150 listed), and one of them, **DX747** (esbenvb, GPL-3.0 with SDK linking exception, v0.1 beta, 2026-11), does almost exactly what we want: eight parts on separate MIDI channels, a DX7 voice per part, per-part level (CC7), program change per channel, and **DX7 single-voice SysEx (163 bytes, one message) addressed by MIDI channel with no screen selection**. Stock V16 cannot do the custom-voice part. Writing our own firmware from scratch is not realistic (the DX7 engine is a sealed binary), but a small patch on DX747 or M-VAVE's open firmware is. Bricking risk is real but bounded and recoverable with hardware we do not yet own. Ranked recommendation (user priority: official, community, own): 1) official V16 or Open V14 first, if it can take a custom voice per part; 2) DX747 if it cannot; 3) own firmware not needed. Back up first.

**Question:** Is there community or custom FM1 firmware that gives several simultaneous instruments, each with a custom 155-byte DX7 voice we upload over MIDI without touching the screen, with per-part level and fast voice switching? How risky, and could we write our own? Follows [fm1-multitimbral.md](fm1-multitimbral.md).

**Constraints:** Research only: no flashing, no device writes. Our unit runs stock V15 (probable, unconfirmed). macOS host, BLE and USB MIDI.

**Assumptions:**
- Community repos and wikis describe their code accurately. Nothing here was built or run.
- DX747's author-reported "flashed to a real FM-1 and it works" holds. The on-device checklist says most behaviour is only proven in the simulator, so each claim below about DX747 is **unverified on hardware** unless stated.
- GitHub and wiki content was read 2026-12-18 and moves fast (months-old scene).

**Sources:** [awesome-fm-1](https://github.com/cicloid/awesome-fm-1) list; [fm1-dev wiki](https://fm1-dev.github.io/wiki/) (Recovery, Choosing a Base); [esbenvb/fm1-dx747](https://github.com/esbenvb/fm1-dx747) (`DX747.md`, `docs/MIDI.md`, `docs/CONFIG-PROTOCOL.md`, `docs/FLASHING-AND-RECOVERY.md`, `docs/ON-DEVICE-CHECKLIST.md`, branch `dx747`); [m-vave/fm1_open](https://github.com/m-vave/fm1_open) (README, LICENSE, THIRD_PARTY); web search (SynthAnatomy, MatrixSynth, Sonicstate, Adafruit flasher). Chinese and Japanese sources were not searched separately: the awesome list and wiki already index them (for example `aroum/fm1-custom-fw`, `hugelton/Felucca`), and I found nothing new beyond the English-language index. Reddit and forum.m-vave.com were not reachable by the search tool.

## Findings

### 1. What exists

| Firmware | What it does | Licence | Relevance |
|---|---|---|---|
| **DX747** ([repo](https://github.com/esbenvb/fm1-dx747)) | Eight-part multitimbral DX7 module, layers, splits, 64 scenes, USB audio out, 128 voices, DX7 SysEx. Replaces sequencer, sampler and drum machine. Fork of M-VAVE Open V14. Created 2026-11-03, release v0.1 2026-11-06, one issue, 6 stars | GPL-3.0 with FM1 SDK linking exception; sealed engine under M-VAVE's FM1-only permission | **High**: exactly the multitimbral DX7 module |
| **FM1 Open V14** ([m-vave/fm1_open](https://github.com/m-vave/fm1_open)) | M-VAVE's own open firmware: 8 tracks, input channel per track (1 to 16), DX7 library, DX7 single-voice SysEx import | Same as above | Medium: tracks each have a channel, but sequencer-centred; whether voice SysEx is per track is not documented. Maintainers had not answered PRs #12 to #24 as of 2026-11-26 (wiki) |
| sloopDX, FM Lab | Dexed-derived 6-op engines with full on-device editing | GPL-3.0 | Low: single instrument, not multitimbral |
| fm1-firmware-patcher (czietz) | Binary patches to stock V15 (Dexed-matching detune) | Unlicense | Shows binary patching of stock is done, not our need |
| Felucca, X0X, FM-1+VA, SLOOP, others | Other synth engines and groove boxes | various, some closed | Not relevant |
| fm1-base, felucca-bsp, Dinghy, foma | Bases and platform layers for new firmware | MPL-2.0, MPL-2.0, GPL-3.0, GPL-3.0 | For custom builds (section 4) |

Provenance: all are hobby or vendor-sanctioned. M-VAVE itself opened the SDK in October 2026 ("FM-1 Open" announced as a green light for community firmware). The proprietary part is the DX7 engine, `sdk/lib/libfm1_engine.a`: M-VAVE grants copying, linking and redistribution (also commercial) **for FM1 devices only**. Boot and update resources are Apache-2.0.

### 2. Hardware, openness, recovery, brick risk

- **MCU:** JieLi AC791N (WL82 family), PI32v2 core, code executes in place from a 1 MiB SPI NOR. Details in [fm1-firmware-backup.md](fm1-firmware-backup.md).
- **Open or reverse-engineered:** both. Stock firmware is reverse-engineered (FM-1-RE, Ghidra work). Since October 2026 M-VAVE publishes an official open app plus binary SDK. The engine and the JieLi runtime stay closed.
- **Recovery ladder** (wiki Recovery page), easiest first:
  1. Unit starts: reinstall through a web or CLI installer. DX747 and Open both embed the stock V15 for a one-click return (but a return replaces all four voice banks with factory voices, and DX747 erases the stock sample bank on its first scene save, unreadable afterwards).
  2. Unit starts but installer cannot connect: ROM download mode (OCT- and OCT+ for 5 s on Felucca-family; DX747 offers OCT-/OCT+ for 0.4 s, which its own docs call **unverified on hardware**). The soft key SysEx `F0 22 24 35 7D F7` does the same.
  3. Unit dead, nothing on USB: a USB_KEY dongle (FM-1 Transporter, an RP2040 board, D+/D-/GND only, no VBUS), or a second FM1 running M-Unbricker.
- **What tools touch:** normal download-mode tools write only `[0x4000, 0x93000)` (V15) or up to `0xA9000` (V16), sector by sector with verify. The boot head `[0, 0x4000)` is never written, so the ROM loader always survives. Per-unit data (Bluetooth keys, `key_mac`) lives above the app area.
- **Brick risk, our view:** a bad app image is recoverable through ROM mode, because the ROM bootloader in the chip itself is not rewritable by these tools. The real hazards are (a) power loss mid-write, (b) the boot head, which nobody should write, (c) macOS mounting the ROM-mode disk, (d) restoring another unit's dump. The reported recovery count is small ("one", "individual reports"), so the track record is thin, not bad. DX747's own guide says to own a hardware programmer and run a practice round trip before the first flash.
- **Gap in our setup:** [fm1-unbricker-audit.md](fm1-unbricker-audit.md) covers `backup` on macOS (works, with `sudo`). The wiki and DX747 say MvaveFM1Unbricker's **flash writing does not run on macOS**, so a restore from a macOS-only setup is unproven. We would need a Linux or Windows machine, or Felucca's `fm1_rescue` (works on macOS with `sudo`), plus ideally a Transporter dongle.

### 3. Does stock V16 close the gap, and could a patch?

What we want against V16 (from [fm1-multitimbral.md](fm1-multitimbral.md)):

| Need | Stock V16 | DX747 (per its docs, not hardware-proven) |
|---|---|---|
| Several simultaneous instruments on channels | Yes, eight parts, 20 shared voices | Yes, eight parts, 16 shared voices |
| Custom 155-byte voice per part over MIDI | **No.** Param writes reach only the part selected on the screen, and only if it listens on channel 1 or All | **Yes.** `F0 43 0n 00 01 1B <155> chk F7` goes to the part on channel n+1, framed layer; or param changes `F0 43 1n gg pp dd F7`, same addressing |
| No screen needed | No (parts configured on screen only) | Mostly. Parts, channels and levels can be set over a SysEx config protocol (`SET_PART`, `SET_LAYER`, `PART_OP`, commands 25 to 31), added by DX747, **not tried on a unit**. Defaults give eight parts on channels 1 to 8 on a fresh unit, which may be enough |
| Per-part level | CC7 documented, effect on one part unverified | CC7 on a part's channel is the part level, by design |
| Fast voice switching | PC per channel works | PC per channel (bank 0, 128 voices) |
| Switching to a custom voice quickly | n/a | One 163-byte SysEx per part instead of 155 writes at 35 ms (about 5 s on stock): much faster in principle, and one message also removes the partial-write window. Load time unmeasured |
| Per-part FX | One shared chain | One shared reverb and delay, with a **send per layer**. Still no per-part FX chain |

Further DX747 facts and limits:
- DX7 bank dumps (4104 bytes) are dropped by the unit's MIDI input (SysEx over 1024 bytes); single voices of 163 bytes pass. Fine for us: we send single voices.
- DX7 single-voice SysEx sets a layer; the "framed" layer is a part setting kept in scenes, defaulting to layer 1. A single-layer part is never ambiguous.
- Amplitude-mod ("BC") voices stay silent until a controller arrives. DX747 sends breath open after each load; simulator-checked only.
- Replaces stock sequencer, sampler, projects. No FX CC map like stock: CC91 is reverb send, CC7 part level.
- 20 versus 16 voices: marginally worse polyphony than V16.

**Could a small patch to stock V16 fix the gap?** Not without source. V16 is closed. Binary patching (as fm1-firmware-patcher does for detune) is possible in principle but the path (find channel filter and edit buffer code in a stripped PI32 binary, keep the update checksum valid) is weeks of reverse engineering for a result DX747 already ships.

**Could a small patch to DX747 or FM1 Open fix remaining gaps?** Yes, in plain C with the open app: for example a per-part FX send CC, a larger voice pool (bounded by the engine; each engine is sealed), or velocity and scene tweaks. Gap 1: the engine is a binary, so DSP-level changes (per-part FX, new algorithms) are not possible, but MIDI routing, parts, scenes and SysEx handling are in open code.

### 4. Writing our own firmware

- **Toolchain:** JieLi PI32v2 clang 4.0.1 (Windows installer 2.5.3, Linux x86-64 tarball). FM1 Open's build script is Windows-only. DX747 built a Docker route: macOS and Linux with Docker and Node 18+, about 20 s per build, hash-checked. Our Mac is Apple silicon, so the toolchain runs under `linux/amd64` emulation.
- **Bases:** FM1 Open or DX747 (sealed DX7 engine, ready), fm1-base or felucca-bsp (platform only, you write the engine), Dinghy (learning). Simulators exist (browser, Rust) and DX747 has host tests, so most logic can be developed without the device.
- **DX7 engines:** (a) sealed `libfm1_engine.a`: Dexed/MSFA-derived (Apache-2.0 attribution in THIRD_PARTY), 8 engines, 16 shared voices, usable only with M-VAVE's licence for FM1. (b) FM Lab and sloopDX contain open Dexed fixed-point ports on the same chip (GPL-3.0): proof a DX7 engine fits the MCU. A from-scratch engine, or a multitimbral one without M-VAVE's blob, would mean porting MSFA to PI32 and tuning for the 128-frame audio block.
- **Effort estimate (my judgment, no source gives one):**
  - Use DX747 as is: hours, mostly setup of backup and recovery.
  - Patch DX747 (routing, defaults, MIDI config): days, with hardware checks.
  - New firmware on fm1-base with a ported MSFA: weeks, plus risk on CPU budget. Not justified.

## Conclusion

1. The ask is mostly met by an existing firmware (DX747), not by stock V16 and not by new work. Confidence: medium. The design and SysEx addressing are documented and consistent with a sound approach, but the project is a month old, with one author, and its on-device checklist is mostly unticked.
2. Bricking is bounded: the boot head is not touched by installers and ROM mode exists, but our recovery tooling on macOS is unproven for writing, and DX747's own ROM-mode chord is untested. Do not flash without a second recovery path.
3. A from-scratch firmware is not worth it. If DX747 falls short, patch DX747 or FM1 Open.
4. Unknown: whether our unit is V15 or V16, flash variant, SysEx dump speed on the real unit, DX747 single-voice load latency, CPU headroom with eight engines plus our note density.

**Outcome:** Nothing decided yet. User priority is official first, then community, then our own. Ranked recommendation:

1. **Official (stock V16 or later, or M-VAVE's own FM1 Open V14): try first.** V16 gives multitimbral parts, per-channel Program Change and 20 voices, with a normal M-UPGRADE update and the vendor's own return path. It cannot take a custom voice per part over MIDI (writes reach only the screen-selected part), so it fits only if stored presets are enough, or if a hardware check shows V16 routes a single-voice SysEx by channel (untested; check 5 in [fm1-multitimbral.md](fm1-multitimbral.md) extends to this). FM1 Open V14 has a channel per track and DX7 voice SysEx import, but whether voices are addressed per track is undocumented: read its source before dropping it. Both are officially sanctioned, so the recovery story is the vendor's.
2. **Community (DX747): the fallback if official cannot take custom voices per part.** It does exactly that, by design, but it is a one-author v0.1 with mostly simulator-only proof. Needs a second recovery path first.
3. **Our own firmware: not needed.** Only a patch to DX747 or FM1 Open if the community build lacks something small. From-scratch is not justified.

Either way, first: back up with the runbook in [fm1-unbricker-audit.md](fm1-unbricker-audit.md), then confirm the unit's version. Each step needs the user's approval. Hardware checks after any change: single-voice SysEx on channels 1 to 3, per-part CC7, PC latency, voice stealing near the voice limit.
