# FM1 DSP port feasibility (Marinas Lab)

Researched 2026-12-19. Status: concluded (desk research; unverified items marked).

**Summary:** Porting the Marinas Lab synth (modal drum, wood hit, bass, flute, noise, reverb) to FM1 custom firmware is plausible only as a small, fixed-point, block-based voice set on the JieLi AC791N, not as the Python engine. Nothing was measured on hardware: chip speed, free RAM and the CPU left by the sealed DX7 engine are unverified. Next step is to measure a toy voice, not to design.

**Question:** What do we know about the FM1's chip, sample rate, RAM, flash, audio block deadline and toolchain, to judge porting the Marinas Lab DSP to custom firmware for stand-alone playing?

**Constraints:** Desk research only. Nothing flashed. Builds on [fm1-custom-firmware.md](fm1-custom-firmware.md) and [fm1-firmware-backup.md](fm1-firmware-backup.md).

**Assumptions:** Facts below come from our earlier research docs and the community firmware docs they cite; this pass did not re-fetch them.

## Findings

| Item | What we have | Status |
|---|---|---|
| Chip | JieLi AC791N (WL82 family), PI32v2 core | From [fm1-custom-firmware.md](fm1-custom-firmware.md) section 2 |
| Flash | 1 MiB SPI NOR, code executes in place; app area `[0x4000, 0x93000)` for V15 or up to `0xA9000` for V16 (about 0.6 to 0.66 MiB) shared with the DX7 engine, voices and samples | From the backup doc; free space for new code **unverified** |
| RAM | Not stated in our docs | **Unverified.** Read the SDK headers and linker script in `m-vave/fm1_open` before sizing buffers |
| Core clock, FPU | Not stated | **Unverified.** Assume no hardware floating point until the SDK says otherwise; plan fixed-point |
| Sample rate | Not stated in our docs. Dexed-derived engines run at 44.1 or 48 kHz | **Unverified** for the FM1 |
| Audio block | Engine renders 128-frame blocks (the doc notes "tuning for the 128-frame audio block") | Block deadline = 128 / rate: 2.9 ms at 44.1 kHz, 2.7 ms at 48 kHz, if the rate is as assumed |
| Toolchain | JieLi PI32v2 clang 4.0.1; FM1 Open's build script is Windows-only; DX747 provides a Docker build (macOS and Linux, Node 18+, about 20 s) | From the firmware doc; Apple silicon needs `linux/amd64` emulation |
| Engine access | DX7 engine is a sealed `libfm1_engine.a`, usable only on FM1 devices; open Dexed ports (FM Lab, sloopDX) prove DSP of this class fits the MCU | From the firmware doc |
| Test aids | Browser and Rust simulators; DX747 has host tests | Logic can be developed on the Mac first |

### What the port would need

- The Python engine renders the whole song in arrays at import. A port needs per-voice state and per-block rendering: modal resonators (a few biquads or sine oscillators with decay), a noise burst through a bandpass, an envelope, a pitch drop on hit, and a short reverb or none. A flute is a phase-modulated or waveguide voice.
- Cost is roughly (voices) x (modes per voice) multiply-adds per sample. A drum with 6 modes at 48 kHz is on the order of 0.3 M multiply-adds per second per voice; this is an estimate to confirm by measuring, not a result.
- The DX7 engine already uses the CPU; headroom with it running, or with it replaced, is **unknown**. Replacing it removes the DX7 compatibility that makes SysEx export possible.
- Memory for reverb delay lines (tens of kilobytes) is probably the biggest single cost if RAM is small.

## Conclusion

Feasible in principle, unproven in numbers. We cannot give a polyphony or latency figure without a hardware measurement. Order of work:

1. Read the FM1 Open SDK for RAM, clock, sample rate, FPU and the audio callback. (Desk work, no device.)
2. Write one modal-drum voice in fixed-point C, run it in the browser or Rust simulator and on the host with a 128-frame loop; count operations per block.
3. Only with the user's approval and a backup (see [fm1-unbricker-audit.md](fm1-unbricker-audit.md)), time it on the unit.

Do not flash during Marinas Lab v0.2.

**Outcome:** Idea recorded in `docs/product/ideas.md` (stand-alone Marinas synth on FM1). No decision.
