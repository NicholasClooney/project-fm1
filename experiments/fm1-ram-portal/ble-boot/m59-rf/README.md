# M59 offline RF study

**11,051 B raw, 8,964 B packed including tables and decoder.** New
control and search code uses the [M53 mailbox](../m53-boot/rf-study/README.md)
and external Sleep3 data. This is a partial, offline measurement. No
target execution, hardware access, boot link or claim of radio readiness.

## Reproduce

From the experiment with host clang, Python 3.9+, the unmodified Sleep3
fm1-base root and the M53 PI32v2 LLVM 23.1.8-1 bin directory, run

```sh
python3 -B ble-boot/m59-rf/study.py "$base" "$TOOLCHAIN"
TOOLCHAIN="$TOOLCHAIN" sh ble-boot/m53-boot/rf-study/test.sh
python3 -B ble-boot/sizing/radio/test_rf.py "$base"
python3 -B -m unittest discover -s ble-boot/m53-boot/radio
```

Use the complete snapshot. The M45 ablation with an empty
fm1_ble_rf_init cannot supply group 14. study.py checks four SHA-256
digests, creates scratch/m59.* and executes only native host tests.
Do not load or distribute the scratch outputs. The external Apache-2.0
V15 capture (Zhuhai Shengke / M-VAVE, JieLi, changed by Optimist) and
VGA data (JieLi and Charles Vestal) stay local with their notices.
The [M47](../../docs/research/rf-minimization.md) encoder substitutes
the ramp and spans. The reference keeps the original program and
decodes its repeated window records directly. The inherited interpreter
is used only inside M47's native mocked oracle.

## PI32v2 r3 -Oz

All sizes are bytes. Raw at 01C02000 includes alignment before constants.
Add one byte before BSS in each new row. Packed includes the six-byte
stream header and 216-byte M53 decoder. Expansion starts at 01C05000.
Live counts include the packed source, expanded bytes and BSS, excluding
the gap, stack and external fixtures.

| Link | Raw | Packed | BSS | Static RAM raw | Live packed | Gap |
|---|---:|---:|---:|---:|---:|---:|
| Compact RF |11051|8964|1136|12188|21152|3324|
| Reference RF |12311|10261|1136|13448|23709|2027|
| Compact RF plus all M53 bus commands |12475|10308|2648|15124|25432|1980|

Compact text 5,320 and rodata 5,731 include 5,551 external bytes
(4,491 program including PHY and LUT deltas, 172 addresses, 208 field
descriptors, 512 AGC, 168 VGA). Reference external data totals 6,855.
No writable initialized section. The original probe alone measured
2,678 raw / 2,751 packed / 5,268 static RAM. Increment over that probe
in the union is **9,797 raw / 7,557 packed / 9,856 RAM**. Separate sums
overcount by 1,254 / 1,407 / 2,332 respectively, including decoder
reuse, layout and compression effects. These are link deltas. The union
retains both entry paths and shares the channel table, calibration
helpers and mailbox. It measures overlap only. No combined lifecycle.

Stack reports on entry → radio → sweep → metric → component → window →
bbp → idle → get sum to 208 bytes compact and 224 in the union.
Decoder uses 40 separately. No measured high water, startup, real bus,
timer, caller records (106/107/108, at least 2/7/20 bytes with a
three-pointer array), interrupt frames, LL or updater. Commands 6/7
start and stop the simulation. Commands 0–5 exist only in the union.
Only the pinned program is supported. The decoder checks lengths,
distance, all truncations and CRC against the relinked expanded bytes.

## Evidence and tests

- Sleep3 BLE-HW-FACTS §§5 and 16 and M47 supply groups 2–13.
  Both PHY passes, group 5's 16 writes, A00 bit 14, 18 reads,
  six RMW marks, 101 trim marks and 512 SPI arguments are retained.
  For seeds 0, 1 and 173 each native run matches 3,351 ordered
  section, register, burst, window, direct BBP, SPI, wait and scan/trim
  events against test_rf.py. Both sides mock live calibration and LUT
  patches in this comparison. It excludes ticks, separate field and
  read diagnostics, interrupt boundaries and group 14.
- RF-CALIBRATION §§3–6 supply BBP, analog modes, estimator, two peak
  reads per VGA step, LO, signed-byte TX DC, TX and RX gain/phase,
  four signed RX DC approximations and BT conversion. Keep wide TX
  balance and phase minima per §4.2, including values outside int8.
  Strict improvements preserve ties. Use the existing M53 scan and
  filter. Replace captured bank bits before applying the M53 patch.
  PA LUT entries 224–255 retain the capture, so require the §3.3
  fixed board profile. No arbitrary PA LUT support or VM access.
- Group 14 follows the complete fm1_ble.h behavior, including four
  100 µs requests, channel generation, all 128 AGC words and thresholds.
  Apply §5 compensation after the analog defaults. Check D high and
  packed low bits. The 24 MHz fixture requests 25,997 µs including
  157 µs in the replay, VCO pulses and six ADC waits. Each successful
  search makes 2,722 estimator starts. This excludes bus service time.
- Host UBSan/bounds checks ties and a second plant with LO 19/85,
  TX balance −180, phase 131, DC −17/9, RX DC 37/−13 and RX balance
  24, phase −8. BT results are 03100BFC and 80F07F69. Inject rejected
  lock, missing quiet confirmation, last SPI failure, busy BBP,
  filter mismatch, low ADC, stuck estimator and two D corruptions.
  Reference and compact builds match all 2,258,651 request tuples
  byte for byte across the eleven cases. M53 bus and decoder tests,
  five stage tests, 14 radio tests and nine M47 variants passed.

## Remaining gaps

- The capture skips 3,537 transactions including 539 window-D reads
  in group 10. HW §16.2 names a 128-step loop and entries without the
  complete algorithm. The skip remains unpriced. No independent
  derivation of PHY, AGC, VGA or RF-die constants. No VM save, drift
  tracking, frequency characterization or verified board profile.
- The volatile mailbox has no real transport. SPI, LOCK and QUIET are
  injected replies. 32-poll limits, VGA ceiling, delay requests, channel
  token and deterministic estimator replies are study assumptions.
  Burst order is preserved without precomputation or masking. Capture
  register addresses are inert message keys. No timing or settling proof.
- Failure attempts mode 5, requests quiet once and permanently rejects
  restart. Normal stop also needs quiet. Mode 5 leaves the synthesizer
  on. Independent idle, analog power-off, restoration, concurrent events
  and safe handoff remain unproven. No IRQ or DMA implementation here.
