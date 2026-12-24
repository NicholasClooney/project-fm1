# t0 whoops extracted from the original

The user decided on 2026-12-24 to use the vocal-like whoops of bars 21 to 28 as cut from the original for now, and first wants to hear how clean the cut is. Three extractions were made and measured; the cleanest by the numbers is the Demucs stem cleaned with v3's drums as a model (method c). **Pending the user's ear.** v3 itself is unchanged.

Listening files: `~/Desktop/stone-age-listen/t0-whoops-extract/` (wav, m4a, `index.md`, `leak.json`). All game audio, local only.

## Methods

All start from the lossless `sabgm_t0.wav` brought to 44.1 kHz, from bar 21 (48.97 s) to the end of the file. Bar 29 is included because the last call rings into it.

| | Method |
|---|---|
| a | Demucs `htdemucs_6s` `vocals` stem, untouched |
| b | a, band-limited to 550 Hz to 7.6 kHz (lowest call 615 Hz, 8th partial of the highest 7.56 kHz) and gated: opens 16 dB under the stem's loudest moment (600 to 2000 Hz), closes at 20 dB under, 4 ms attack, 30 ms release |
| c | a with the same band limit, then each time-frequency cell is turned down by the share of the original's power that v3's drums explain there (v3's drum layer plus deep drum, counted twice, spread over 2 frames and 1 bin). v3's drum layer is the original's bars 1 to 4, so this is "subtract the matching drum-only bar", done on levels instead of samples |

Subtracting the drum bar sample by sample does not work (the best bar pair cancels by 7 dB, see the [instrument split](t0-instrument-split.md)). The same mask on the original instead of the stem leaves far more drums (its 3 to 11 kHz level follows the drum pattern with a correlation of 0.46), so c keeps the stem. The mallet is left out of c's model: with it, c took 14 dB of whoop sound away where the mallet's notes sit.

## Leak

Measured on bars 21 to 28. **Leak** is the one number per method: the level of what is left of the drums and the mallet, against the level of the whoops in the same file. Lower is cleaner. The other columns are how much of each sound gets through against its level in the original (0 dB = all of it).

| Method | Leak | Deep drum, below 180 Hz | Shaker and hand drums, 3 to 11 kHz | Hand drum body, 180 Hz to 3 kHz | Mallet cells, bars 25 to 26 against 21 to 22 | Onset match to the drum pattern | Whoops kept |
|---|---|---|---|---|---|---|---|
| original, for scale | +11.3 dB | 0 dB | 0 dB | 0 dB | +8.7 dB | 0.67 | 0 dB |
| a | -14.1 dB | -62.5 dB | -16.7 dB | -18.0 dB | -3.4 dB | -0.14 | -2.9 dB |
| b | -14.4 dB | -84.2 dB | -17.0 dB | -18.4 dB | -2.9 dB | -0.10 | -3.0 dB |
| **c, cleanest** | **-22.4 dB** | -113.1 dB | -28.4 dB | -29.0 dB | -1.9 dB | -0.14 | -4.2 dB |

How each column is measured:

- **Drum cells** are the time-frequency cells where a picture of the drums explains at least half of the original. Two pictures are used, v3's drum layer and the Demucs `drums` stem, and the figure is the worse of the two, so c is not judged only by the model it cleans with. It can still flatter c.
- **Deep drum:** everything below 180 Hz, where the whoops have nothing.
- **Mallet cells:** the level where the mallet's notes sit, bars 25 to 26 against bars 21 to 22 (same whoops, same drum bars, no mallet). Above 0 dB the mallet leaks. All three are below 0 dB: no mallet leak can be measured, and the stem loses 2 to 3 dB of whoop sound there instead.
- **Onset match:** correlation of the rises of the file's 3 to 11 kHz level with those of the drum pattern. No method follows the drum hits; the small negative values mean the stem dips where a drum hits.
- **Whoops kept:** level in the cells where the original is 10 dB above v3, against the original.
- On a synthetic check (a "stem" with a tenth of the drums left in) the drum columns read -20 dB as they should (`tools/test_t0_whoops_extract.py`).

What the numbers say:

- The gate in b barely moves the leak (0.3 dB): it is shut only a quarter of the time, because the calls nearly join up, and what leaks sits under the calls. Its gain is the band limit below 550 Hz.
- c removes about 11 dB more of the drums than a and costs 1.3 dB of whoop level. Whether that cost is audible as a hollow or watery tone is for the ear.
- The stems are quiet: -29 dB against the original's -14 dB for the same bars. Demucs keeps the calls' core and gives part of their sound to other stems, so the whoops added to v3 may sit further back than in the original.

## Files

Whoops alone are wav at the original's 22050 Hz, so nothing is added above 11.025 kHz. AAC at 256 kbps needs 44.1 kHz, so each m4a is made from a 44.1 kHz copy of the same band-limited sound. The two v3 files are at v3's 44.1 kHz; the whoops in them hold nothing above 11.025 kHz.

- `original_bars21-28`
- `a_demucs_vocals_whoops_alone`, `b_demucs_band_gate_whoops_alone`, `c_demucs_minus_v3_model_whoops_alone`
- `v3_bars21-28_with_whoops_c_demucs_minus_v3_model`: v3 plus method c at the level it has in the stem, no gain added
- `v3_bars21-28_without_whoops`: v3 as it is, for comparison

## Rebuild

    scratch/venv/bin/python -I tools/t0_whoops_extract.py <lossless sabgm_t0.wav> <demucs htdemucs_6s folder of the lossless original> ~/Desktop/stone-age-listen/t0-v3 ~/Desktop/stone-age-listen/t0-whoops-extract

The venv and the Demucs run are described in the [instrument split](t0-instrument-split.md#clips).

## Open

- The user's ear: which method, and whether the extracted whoops are good enough to go into a t0 version.
- A version with extracted whoops holds more game audio than v3 (which has only the drum layer); it stays local like every full mix.
- Level: the whoops are added as extracted. Matching the original's loudness in bars 21 to 28 would need a gain the leak rises with.
