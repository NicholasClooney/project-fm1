# EVE style profiles

Researched 2026-12-18. Status: concluded.

**Summary.** The five favourites tend toward dark, sustained sound with room for movement in loudness. Start with 551806948 for organ-like sustain and 165908222 for broad swells. The recordings cannot establish instrument identity.

**Question.** Which qualities could guide original FM1 music, and do the favourites share steady, harmonically rich tones?

**Constraints and assumptions.** Use local decoded WAVs and retain only [mix statistics](../../profiles/eve.json). The seven liked tracks and five favourites overlap on 115998951 and 165908222. Each track counts once in its group. A beat estimate can follow subdivisions, especially in sparse music. Descriptions infer mood and plausible instruments from the measurements.

## Findings

F marks a favourite, L a like. Spread is the difference between the 90th and 10th percentiles of RMS in dB. The last two columns give percentages of active three-second windows.

| ID | Group | BPM | Attacks/s | Centroid Hz | Spread | Steady % | Rich % |
|---|---|---:|---:|---:|---:|---:|---:|
| 105010694 | L | 108 | 1.87 | 1306 | 10.34 | 48.9 | 0 |
| 115998951 | LF | 108 | 3.39 | 717 | 12.52 | 44.1 | 3.1 |
| 139921966 | L | 123 | 1.58 | 1907 | 15.04 | 47.0 | 1.0 |
| 162625935 | L | 108 | 3.72 | 1119 | 11.30 | 51.0 | 7.8 |
| 165908222 | LF | 108 | 2.15 | 577 | 16.34 | 59.3 | 3.2 |
| 378562484 | L | 108 | 1.30 | 897 | 10.90 | 28.2 | 0 |
| 472742870 | L | 117 | 3.71 | 510 | 7.31 | 89.3 | 16.1 |
| 175577750 | F | 129 | 5.96 | 863 | 8.43 | 64.4 | 7.2 |
| 228454503 | F | 117 | 1.24 | 1167 | 9.95 | 64.8 | 4.1 |
| 551806948 | F | 108 | 1.62 | 869 | 10.92 | 92.5 | 19.9 |
| Favourites median | | 108 | 2.15 | 863 | 10.92 | 64.4 | 4.1 |

Run the [StoneAge analysis](stoneage-style-profile.md) with one argument like `105010694=scratch/eve/105010694.wav` per ID. For the additional sustain check:

1. Average channels at native rate. Take one-second Hann FFTs without overlap, keeping bins below 4 kHz. Slide by one frame over triples of complete frames. Skip triples whose highest peak is over 40 dB below the track maximum.
2. In the middle frame take local peaks at 55–440 Hz within 18 dB of the triple maximum. Interpolate each frequency with a parabola through three log magnitudes. Round multiples 1–8 to the nearest Hz.
3. Count a partial if it remains a local peak in the same bin across all three frames, stays within 30 dB of the triple maximum, varies by at most 6 dB and loses at most 3 dB from first to last. Steady requires a qualifying fundamental. Rich also requires two qualifying upper partials of that fundamental. Count each window once per test.
4. Take the median of each reported measure across the five favourite IDs. Overlapping windows measure persistence and are correlated.

**Conclusion.** All five favourites have some rich windows, especially 551806948. The 16.1% for 472742870 shows that this quality extends beyond the favourites. A synth pad or stacked voices can pass, while vibrato, slow fades or changing chords can hide an organ. Zero means no match under this strict test.

## Original FM1 settings

Use a half-time pulse and a fresh tonic. Rates count new notes across all layers. Hold the lower voice through upper changes. These are composition suggestions, with brightness controlled by FM modulation depth.

| ID and handle | Character | BPM / scale | Notes/s and MIDI range | Harmony and FM envelope |
|---|---|---|---|---|
| 105010694 · Glass orbit | A spacious, unhurried drift has moderate swells. Bright glassy bells seem plausible high above a soft bass pad. | 54 major | 1–2, 31–72 | Open fifths, bell modulation falls quickly |
| 115998951 · Shadow pulse | A restless undercurrent moves beneath a slow, dark surface. A rounded bass pulse and occasional organ chords could rise and retreat together. | 54 Dorian | 2–3, 29–58 | Pedal with shifting fourths, short bass and legato upper voice |
| 139921966 · Ice flare | Sparse attacks leave a suspended feel even at a quicker pulse. A brilliant high chime layer over low strings could produce the dramatic surges. | 62 minor | 1–2, 31–79 | Widely spaced thirds, swell modulation over four bars |
| 162625935 · Low machinery | A measured, busy tread feels tense. Low reed tones and muted metallic taps suggest a moderately bright surface with rolling accents. | 54 minor | 3–4, 34–57 | Alternate fifths and fourths, short taps over sustained reeds |
| 165908222 · Tidal bass | A slow, brooding wash makes the largest swings in level. A very dark bass pad might swell into soft organ-like mids and recede. | 54 minor | 1–2, 34–63 | Hold fifths for two bars, low modulation and long attack |
| 378562484 · Distant breath | A hushed, almost beatless texture rises and falls gently. Soft-edged flute tones could emerge from a dim, diffuse pad. | 54 minor pentatonic | 0.5–1, 29–55 | Leave gaps above a pedal, slow release and light modulation |
| 472742870 · Submerged motor | Small rapid movements sit over an unusually stable, very dark floor. A low organ drone with muted ticks would keep the intensity nearly constant. | 59 minor | 2–3, 28–62 | Change harmony every four bars, fixed sustain and narrow velocity range |
| 175577750 · Relay sparks | The busiest pulse gives this one an alert, propulsive feel. A steady reed bed and quick, soft plucks could keep the top subdued and levels even. | 65 major pentatonic | 4–5, 35–60 | Rotate suspended chords, short pluck decay over held bass |
| 228454503 · Halo drift | Widely spaced entrances give a quiet floating feel. A luminous string pad over a sustained low pipe tone could broaden gently in volume. | 59 minor | 0.5–1, 32–60 | Overlap fourths, slow attack and medium modulation |
| 551806948 · Deep organ drift | A stately, slow pulse leaves the warm low register exposed. Steady harmonics suggest an organ-like layer with restrained treble and gradual swells. | 54 minor | 1–2, 36–60 | Sustain octave and fifth, steady integer-ratio FM with small velocity changes |

**Outcome.** [Idea recorded](../product/ideas.md). Audition these settings on original material before integrating them into the engine.
