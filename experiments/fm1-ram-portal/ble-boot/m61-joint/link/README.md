# Offline joint size audit

**BLOCK.** Even the smallest full packed estimate exceeds 16,112 bytes
by 1,729. Its disjoint expansion also needs 9,929 more private RAM bytes.
These are measurement ELFs only. Never load them.

## Reproduce

From the experiment, use Python 3.9+, host clang and the M53 PI32v2 LLVM
23.1.8-1 bin directory. This tree includes the pinned M57
staging sources from 6bc68c7. Follow
[RF](../rf/README.md) for the external Sleep3 base and M48 archive.

```sh
M57=.
python3 -B ble-boot/m61-joint/rf/check.py "$base" "$TOOLCHAIN" "$archive"
# Set d to the printed scratch directory containing m61_rf.o and tables.h
python3 -B ble-boot/m61-joint/link/joint.py "$TOOLCHAIN" "$M57/m53/staging" "$d" --rf-object "$d/m61_rf.o"
```

For M59 only use its study.py output directory and omit --rf-object.
Append C modules and explicit roots to mock and LTO links with repeated
--source and --root. For example, with M59 alone add
`--source ble-boot/m61-joint/io/io.c --root m61_spi --root m61_poll --root m61_dma`.
This costs 600 raw bytes in either non-LTO mock. Roots retain code without
modeling calls. Keep scratch private with the original data notices.
The script reads ELF sections in memory. Only native host tests run.
With --rf-object, check.c also exercises play_entry through every shutdown
step. Each step must reject a fault, missing confirmation, a high timestamp
word, tick 500, missing evidence or a coverage gap. The receiver stays
closed on retry. The valid path records exactly one spy call.
Exit zero means accounting and decoder checks passed, even on budget failure.

## PI32v2 r3 -Oz, bytes

| Link | Raw | Raw excess | BSS | Stream | Packed | Packed excess | Private deficit | Frame sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Compact roots |19188|3076|1564| | | | |1792|
| All bus roots |20612|4500|3076| | | | |1836|
| Compact mock |19232|3120|1592|16336|16760|648|7728|1808|
| Compact LTO |19392|3280|1592|16553|16977|865|8105|unknown|
| All bus mock |20656|4544|3104|17682|18106|1994|12010|1852|
| All bus LTO |20900|4788|3104|17911|18335|2223|12483|unknown|
| Full mock |20572|4460|1656|17631|18055|1943|10427|2096|
| Full mixed LTO |20288|4176|1656|17417|17841|1729|9929|unknown|

Independent roots retain original M53 boot (3904), M57 run (4137) and
M59 RF (11051 compact or 12475 with bus commands 0–5). Rename RF entry
to rf_entry to avoid the M57 spy variable. Joint raw includes alignment
and section ordering. Neither summed sizes nor independent compressed
streams predict the joint link. play.c replaces the empty PLAY stub with
one synthetic dispatch (8 for run, otherwise RF). Both bus variants share
the mailbox and calibration code within M59. LTO uses -fno-jump-tables
throughout to keep inline jump data out of the instruction audit.
Non-LTO uses that flag for RF, IO and decoder only.

Full replaces M59 with the precompiled M61 RF object, including RAPP.
full.c includes shutdown.c and thereby stage.c exactly once. Command 1
passes three synthetic 2/7/20-byte records, 0 stops with null. Otherwise
a 44-byte Event snapshot routes reception to run and ops 7 onward through
m61_shutdown. Reject fault, absent confirmation or a
64-bit shutdown tick outside [0,500) before conversion to the gate ABI. Keep the IO SPI,
poll and DMA functions as three additional GC roots. Their callbacks,
state, buffers and evidence sources are external. RF mailbox and IO
are disconnected. No repeated event driver, real timers, independent
synth-off confirmation, reset isolation, IRQ ownership, DMA visibility,
or radio readiness. M58 observations remain external. The only staged
destination is the M57 spy. No execution of received data.

## Audit and RAM

The linker relaxes only the boot storage ceiling for measurement and
keeps identity, startup, normal local handoff and resident rescue.
Check input objects, allocated sections against the map, undefined symbols,
disassembly, RF tables, SHA and payload. Trace direct call and tail jump edges from normal through boot
to step and SHA in mock and LTO links, plus run and RF in full. Check
non-LTO boot calls local, fallback and PLAY, and PLAY reaches run and RF,
plus shutdown → run in full. This checks static edges only. LTO may inline calls.
Its map identifies merged code and retained data. The static frame sum
charges all .su rows including unused helpers once assuming acyclic code.
No LTO .su, interrupt frames, external callback bound or measured high water.

Offsets from 01C00000. Raw plus BSS fits [2000,9400), below SSP
[9400,9800) and SP [9800,A800). Payload alone reserves [30000,46000)
NOLOAD. No updater, vector, alias or payload reuse credit. Caller packets
and external fixtures excluded. The 16-byte outer wrapper is already
deducted from 16,128.

Pack the entire linked body after the first 160 bytes in one M53 stream
including six header bytes. Charge those 160 startup bytes once (entry,
padding, identity and normal), 44 wrapper bytes, 216 decoder bytes and
four bytes for the prefix result before the stream. Prefix frame sum 44.
Host checks byte equality, every truncation, wrong output length, header,
CRC, literal and invalid initial distance. The separate prefix ELF only
models cost. Output at 20A0 would overwrite decoder and stream. Reject it.
Even ideal disjoint placement lacks packed + raw − 160 + BSS − 0x7400
bytes. No transfer stub, expanded BSS initialization, cache synchronization,
relocation or safe decoder placement claimed. No flashable output.
