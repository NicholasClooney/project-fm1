# Entrance marks on t0

`tools/entrances.py` marks where a new sound enters, so the user only confirms. On `sabgm_t0` it gives 11 marks for the user's 8 markers of 2026-12-23. Five of the six measured entrance moments have a mark within 0.4 s (markers 1, 2, 3, 5 and 8). The sixth, where the mallet and the plucked string enter together (markers 6 and 7), has one mark that sits 1 s early. Marker 4, the fill the user doubted, has a mark 0.7 s late. Four marks are extra. Measured 2026-12-25 (M99); the user has not yet answered the marks.

## Method

Third-octave bands, one moment every 46 ms. Each moment is compared with the 5 earlier moments whose spectrum is closest to it. A band more than 3 dB louder than in all five is new there. New bands within 0.6 s become one mark, dated at the first moment that reaches half the peak. A mark within 1.5 s of the last one, with most of its strength in or beside bands that were just new, is folded into it (a new pitch of the same sound). Marks under strength 16 (summed dB) are dropped.

An earlier try compared each band with the loudest it had ever been. It missed the shaker and the whoops, which enter under louder drums, and was dropped.

## Result

Source: the lossless `sabgm_t0.wav` (22050 Hz, 8-bit). Entrance times are the measured ones in stone-age-decode's `t0-instrument-split.md` (branch `m91-t0-instrument-split`), which the user's markers confirmed.

| User's marker | Measured entrance | Agent mark | Difference |
|---|---|---|---|
| 1, 0:00.00, two drums | 0.00 s | e01, 0.00 s | 0 |
| 2, 0:02.04, triangle | 2.16 s | e02, 2.23 s | +0.07 s |
| 3, 0:05.73, shaker | 5.22 s (first soft stroke) | e03, 5.25 s | +0.03 s |
| 4, 0:07.71, same hand drum? (a fill, not new) | 7.67 s | e04, 8.41 s | +0.74 s, later in the same fill bar |
| 5, 0:09.66, lead | 9.79 s | e05, 9.85 s | +0.06 s |
| 6, 0:29.18, mallet | 29.38 s | e07, 28.33 s | 1.05 s early |
| 7, 0:29.61, plucked string | 29.38 s | e07, the same mark | no mark of its own |
| 8, 0:48.85, voice | 48.97 s | e09, 49.37 s | +0.40 s |

Extra marks: e06 14.54 s, e08 35.67 s, e10 59.12 s (the mallet returns in bar 25), e11 68.96 s (bar 29, where the loop restarts). The user answers these with "same as an earlier one" or "not new".

## Limits

- One mark is one moment. Two instruments that enter together (markers 1, and 6 with 7) get one mark; the user names both in the name field.
- e07 marks the lead's held C5 at 28.16 s, whose overtone is the mallet's first note. The mallet and string entrance at 29.38 s was folded into it. Its clip runs from 27.7 to 30.7 s, so the entrance is audible, but the flag is early.
- The settings were tuned on t0 alone. No other track has been checked.
- The agent cannot hear. A mark says the spectrum changed, not that an instrument entered.

## Repeat it

```sh
scratch/venv/bin/python -I tools/entrances.py ../../scratch/stoneage-orig/sabgm_t0.wav --track t0 --bar-seconds 2.4485 --truth truth.txt
```

`truth.txt` holds `seconds label` lines. The run took 0.2 s and 0.5 GB at its peak.
