# M53 A · independent boot sizing

**Size PASS, synthetic model PASS, hardware BLOCK.** The final raw PI32v2
link takes 3,904 of 16,112 bytes. No radio, receiver, trust policy or
installer. No device, flash writes, credentials or execution of input bytes.

## Reproduce offline

Run from experiments/fm1-ram-portal with PI32v2 LLVM 23.1.8-1
(580601cea49c7ecbcc903a7e4dd81c1aeee0e4ad), Python 3 and host Clang with UBSan.

```sh
TOOLCHAIN=/absolute/path/to/llvm/bin sh ble-boot/m53-boot/boot/test.sh
```

All outputs stay in scratch/m53/boot. link.sh compiles startup.S, board.c,
boot.c, nor.c and play.c with io.h, then links only these five objects with
boot.ld. No CRT, runtime archives, MBL stages, fm1-base, SDK or generated
symbols. fake.c is host-only. audit.py checks dependency lists, map inputs,
undefined symbols, section addresses and bytes against ELF32 LOAD ranges
and objcopy output, entry disassembly and the surviving PLAY call. The only
indirect call is the local handoff. BANKCB stays in memory. Negative checks
cover capacity and RAM edges, collision, omitted section, orphan, missing
byte, truncation and both CRCs. No custom pack trial or decoder credit.

Register fields, constants and formats follow the bundled
[SPEC](../../../wifi/m-apps/m-bootloader/docs/SPEC.md) §§2–4, 5.1–5.4,
6.1–6.2, 6.5, 7, 8.1–8.2 and 11.2. Compared with M50 profile scratch/B
(v3.1 reference per M44), the SPEC changes concern SD/panel startup only.
See the [plan](../../../docs/development/independent-boot-plan.md) for M50–52 comparisons.
No existing boot implementation or pack allowance enters the link.

## Measured link

| Raw component | Bytes |
|---|---:|
| entry + gap + identity + continuation | 18 + 46 + 48 + 48 |
| board text | 1068 |
| boot text | 320 |
| NOR/XIP text | 2152 |
| PLAY return | 2 |
| constants including merged strings | 199 |
| final alignment | 3 |

First full link 3,832 B. Whole-link change +72 B after accepting absolute
PRCT at zero, allowing only blank unused directory tails and requiring
at least one halfword at entry. Final room 12,208 B. Both rows include
46 B before identity and 3 B at the end. Final wrapper adds 16 B for
3,920 B of 16,128. Physical exclusive end 0xFF0 from 0xA0, limit 0x3FA0.

Offsets from 0x01C00000. ROM load [2000,2F40), then BSS [2F40,3060)
including 160 B metadata, 96 B shared buffer, 4 B dummy and 28 B state.
Through key scan, normal checks, handoff and rescue these same 4,192 B
remain reserved. DMA targets never move. 25,504 B left below 9400.
SSP [9400,9800), SP [9800,A800) add 5,120 B reserved, total 9,312 B.
No other RAM allocation or vector writes. Sum of all static .su frames
384 B bounds the acyclic boot C frames assuming compiler accounting.
No measured stack high-water mark, ROM exception cost or app stack bound.

SHA-256 from test.sh

```
clang 0a6455b3c7c862c20a4d3fb951cff96c4c82984d1c86c1280e25aaf1d2003089
ld.lld 9078627dca7ec6fa4a05672886718795c01a27c3112392396cddd22aa781ac7c
llvm-objcopy d245edd757e574801d603acd0530456bec31fe51eb0379a2c11f3cc0f30b756c
llvm-objdump 5595e1cdce425ad65ac4741e8caa029e23ae8dda0523666b1d8a993e3e41ec4c
llvm-readelf 1e0f5633a1bcc915e4973a2192aba02aee811de28b39e38faf2f71bb9e796e9a
llvm-nm 3e8ab555408d980665b75fe4b0fc1eff5c1efdce5b5aa888352b31eb019aa939
a.elf d272ef4d5e9b13d0d30d20102c91d2f5a5493b96b9cb4a66c5543cd2e14aa242
raw 61495def4cf5fdcdcb6c174c4a811b4695a5176cd05d70c41f5c6bff5241e33c
link.map a5b55652f276bd542fda0b4e876c119ab384391f1d2229c8c74c99837266496b
asm 25ccae38d1e98bfd20e29e5ad75033414967d55b604534cfb9bde059ac7e205a
```

## Model and limits

36 cold processes exercise the C logic with synthetic decoded data.
The fake advances Timer0, models P33 byte transactions, checks GPIO
edges and hold duration, allows only read opcodes, checks DMA phases,
cache ranges and handoff context, guards poisoned retained RAM and
ignores every reset to exercise watchdog fallback. The handoff spy
always returns. Refusals make zero calls. Assembly is inspected and
its matched BSS loop replayed separately on poison. No CPU emulation,
analog model, actual decryption, NOR write path or proof of authenticity.

Deliberately narrow layout. Base zero, fixed top records, compact 96 B
configuration with exact clock settings only, 1 MiB, existing QE and
quad output, single area at 4000, at most eight children in 120 hex
bytes including header. Require ordered disjoint files, both app.bin
and cfg_tool.bin, four-byte aligned entry and blank 00 or FF unused
tail. Other layouts including stock full config may refuse. Unmodified
MAC bytes pass through. Valid RAM requests and UART markers rescue.
No flash updater search on success per §6.2. Mount failure already rescues.
Any missed key sample cancels that key. PLAY only returns to rescue.

Hardware remains unverified. In particular ROM descriptor lifetime,
private RAM and IRQ state around rti, P33 behavior, PLL lock versus
register readback, scan and SPI timing, DMA reachability and abort,
cache/XIP bus stalls, actual directory compatibility, stack peaks and
ROM USB/reset behavior need independent evidence. The polling guards
assume CPU progress and returning MMIO. If reset fails the code requests
watchdog enable and parks. A wedged bridge, failed watchdog, failure
before entry or nonreturning application still needs independent recovery.

## M56 interpreter smoke test

REC and PLAY reach the rescue marker in the M53 machine code. Normal
boot hits an unmodeled register before reading the synthetic NOR.

Run the offline build above first, or reuse its hash-matched raw file at
`scratch/m53/boot/raw` (the latter was used here, 3,904 B, raw and asm
digests as above). From the experiment folder with Python 3 and rustc
(tested with 1.90.0 on Apple Silicon):

```sh
rev=d9ba6277b2456485f03bf2db49cf8a7ac892d368
curl -fsS "https://codeload.github.com/joakimeriksson/fm1-emu/tar.gz/$rev" -o scratch/src.tgz
python3 ble-boot/m53-boot/boot/smoke.py
```

The runner pins the archive and [machine.rs](https://github.com/joakimeriksson/fm1-emu/blob/d9ba6277b2456485f03bf2db49cf8a7ac892d368/crates/fm1-soc/src/machine.rs)
by SHA-256. It extracts only Rust source for isa, core and soc into
temporary scratch space and builds directly with rustc. On 1.90 it enables
if-let guards for fm1_core only. The reviewed path uses machine::cpu0_step
(PC check and Cpu::step), bypassing package loading, stock boot, JIT,
IRQ delivery, CPU1 and reset processing. No device, ROM, dump or app.

Synthetic post-ROM state per case: Cpu::new at 0x01c02000, r0 points
to a zero descriptor at 0x01c01000, other CPU defaults, Soc::new with
512 KiB RAM, zero retained marker, poisoned BSS (A5), empty XIP and
default erased P25Q80. Advance peripherals 16 ticks per instruction
for speed, with a 45 million step limit. This is arbitrary timing.
Check BSS clearing and r0 at boot, restrict fetches to entry and text,
trap before indirect call 0x01c02ce6 or reset write 0x01c025a4.

| Input | Observed interpreter boundary |
|---|---|
| REC held (13) | keys=1, skips PLAY and local, marker usb_update_mode after 37,564,656 steps |
| PLAY held (12) | keys=2, enters the returning stub at 0x01c02e74, same marker after 37,564,658 steps |
| No key | keys=0, enters local, first unknown access on step 4,034 at 0x01c026ea, bytes 40 ea 00 60, 32-bit zero store to 0x40200 |
| No key, diagnostic continuation | Allow logged unknown stores. SPI commands 9f/05/35 return final bytes 14/00/00 hex. QE clear causes refusal. Cleanup logs zero stores to 0x13000 and 0x40200. Marker after 4,962 steps. |

No unsupported opcode was reported. The diagnostic uses the emulator's
existing handling of unknown writes. Its spiflash.rs returns zero for
0x35. No read_at, directory validation or DMA was reached. Neither the
marker nor modeled register readback proves hardware behavior, reset,
ROM fallback or recovery.
