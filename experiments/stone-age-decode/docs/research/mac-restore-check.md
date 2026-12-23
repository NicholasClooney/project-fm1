# macOS restore check, 2026-12-23

The handover was restored on a Mac for the first time and both checks from the guide were run. Scores match the guide. "Sample for sample" against the Linux render could not be confirmed, because the bundle holds no reference render or hash.

## Setup

- macOS (Darwin 25.6, Apple silicon), Python 3.12.11, numpy 2.5.5, scipy 1.18.1, librosa 1.0.1, soundfile 0.14.0, mido 1.3.3, ffmpeg 9.1.
- Originals: the ten WAV files in `~/Desktop/stone-age-shortlist/wav/`.
- Command: `sh tools/restore_check.sh ~/Desktop/stone-age-shortlist/wav` (see [../technical/restore.md](../technical/restore.md)). Exit code 0.

## t1 v3.5

| | Guide and log (Linux) | Mac |
|---|---|---|
| Tone, all | 98% | 98% |
| Bars 5-8 | 103% | 103% |
| Bars 9-12 | 85% | 85% |
| Bars 13-20 | 78% | 78% |
| Bars 1-4, 21-28 | "about 100% by construction" | 117%, 112% |

- Render peak 0.849. sha256 of `out/v/t1_v35.wav`: `afd8e409fbe65a6b1a2f27376360f50e5082c7c7a0b4c9a6a19efd467dba4575`.
- A second render in the same folder gave the same hash, and so did an earlier, separate Mac restore found in `~/Desktop/stone-age-listen/`. The render is repeatable on this Mac.
- **Not confirmed: identity with the Linux render.** The guide says the Linux restore re-rendered t1 v3.5 sample for sample, but neither a reference WAV nor its hash was handed over (a full render holds game audio, so it could not be). To settle it, hash the Linux render and compare with the value above.

## t0 v2

| Section | Guide | Mac |
|---|---|---|
| Bars 5-12 (lead) | 92% | 92.0% |
| Bars 13-20 (marimba-like) | 77% | 77.1% |
| Bars 25-28 | 109% (drum layer alone 108%) | 109.4% (drum layer alone 108.4%) |
| Drum layer alone, 5-12 | 53% | 53.0% |
| Drum layer alone, 13-20 | 34% | 34.0% |

`t0try.py` also printed 5-8: 88.8%, 9-12: 95.2%, 21-28: 121.6%, all: 102.4%; the guide gives no figures for those. The bars 25-28 and drum-layer-alone rows came from a one-off call of `t0lib.score` in the restored folder, since `t0try.py` has no such section. sha256 of `out/t0/t0_v2.wav`: `cb08a02363283afc02972bd292945adf50ef22fe381d2737b941f81c822d307b`.

## Simulator

The restored `fm1sim/` compiled on first use and played the v3.5 bass voice (`fmb_v35_plain.vced`) through `fmlib.play`. The FM1 voice search and `fmbass_render.py` were not re-run: the reference bass stem is not in the handover.

## Tests

The bundle includes no tests. This experiment's own: `python3 -m unittest discover -s tools -p 'test_*.py'`, 7 tests, pass.
