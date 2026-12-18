# StoneAge scene styles

Researched 2026-12-18. Status: concluded.

**Summary:** Town is brightest, field has the widest dynamic range, battle stays loud and dungeon leaves the most space. Start with these contrasts when writing original FM1 music.

**Question:** Which broad properties can steer a future `engine.py` scene selector?

**Constraints:** Keep only [aggregate statistics](../../profiles/stoneage.json) in Git. Work from local copies of the [survey](game-music-survey.md) sources. The 22.05 kHz mixes limit brightness comparisons to below 11 kHz.

**Assumptions:** One example per scene, including its intro, is a starting point. Beat tracking can pick half or double time. Onsets include percussion and simultaneous voices can merge.

**Findings:** Reproduce from the repo root with the four Ogg copies in `scratch/game-music/`. For EVE, supply unique labels and decoded WAV paths instead. Analyze a stem separately from a full mix.

```sh
uv run --with librosa python -I tools/analyze_style.py \
  town=scratch/game-music/sabgm_t0.ogg field=scratch/game-music/sabgm_f0.ogg \
  battle=scratch/game-music/sabgm_b0.ogg dungeon=scratch/game-music/sabgm_d2.ogg \
  > profiles/stoneage.json
```

| Scene | BPM | Attacks/s | Median centroid Hz | RMS p90−p10 dB | Dominant MIDI p10–90 | Intro / loop s (manifest) |
|---|---:|---:|---:|---:|---:|---:|
| Town | 99 | 6.43 | 2030 | 8.2 | 34–46 | 2.5 / 68.6 |
| Field | 99 | 5.23 | 1481 | 15.7 | 28–57 | 27.2 / 86.4 |
| Battle | 108 | 5.54 | 919 | 4.4 | 31–37 | 0 / 48.0 |
| Dungeon | 89 | 3.00 | 936 | 5.4 | 31–46 | 21.3 / 64.0 |

Register tracks the strongest smoothed CQT bin (C1–B6), often bass. Centroid and register exclude frames over 40 dB below peak RMS. Section estimates summarize peaks in chroma contrast across adjacent four-second windows. The manifest gives firmer loop boundaries.

For harmony, estimate tuning and use C3–B6 to reduce bass dominance. Compare average chroma with major/minor key profiles (Pearson r). Every two beats choose the strongest major, minor, diminished or suspended fourth template. Count label changes and signed root steps modulo 12 (10 means down two). Open fifths can inflate sus4, the most frequent match in all four mixes (38–58%). Including bass with fixed tuning changed several key winners. Field and battle have especially close alternatives.

## Listening guides for the four scenes

These are interpretations of the mix statistics. Instrument names suggest FM colours. The settings below use the same scene names.

- **Town — Market chimes.** A cheerful walking pulse carries the busiest surface of the four. A bright mallet line over bouncing bass would give the closely spaced attacks clear edges, with modest changes in level.
- **Field — Reed horizon.** The pace matches town, but fewer attacks and a much wider swell give it a wistful, open feel. Try a soft reed above shifting bass and a mid-bright string pad that grows into the foreground.
- **Battle — Brass engine.** A brisk, insistent push comes from repeated low accents and almost constant loudness. Tight bass and clipped brass could supply the weight while keeping the top end dark.
- **Dungeon — Lantern echoes.** A slow, wary tread leaves room between attacks. Let isolated bell tones hang above a quiet, dark drone, with little change in overall level.

**Conclusion:** Use brightness, attack density and dynamics first. Treat the following as original composition settings. Pick new tonics and generate fresh phrases. Note rates count all voices together and leave room for rests.

| Scene | BPM and scale | Harmony (estimated changes/min) | Notes/s and MIDI range | FM direction |
|---|---|---|---|---|
| Town | 100 major | 43, move by fourths or whole steps, resolve suspensions | 4–6, bass 34–46, lead 64–81 | Bright mallet, fast modulation decay |
| Field | 98 natural minor | 36, alternate fourths and fifths with occasional minor thirds | 3–5, bass 30–52, lead 57–76 | Soft reed, swell velocity over 4 bars |
| Battle | 108 minor pentatonic | 39, shift open fifths by 2–3 semitones | 5–6, bass 31–40, accents 52–69 | Punchy low brass, short release, narrow velocity spread |
| Dungeon | 90 major pentatonic | 21, sustain a pedal under fourths and fifths | 2–3, bass 31–46, bells 60–72 | Low modulation depth, dark filter, long reverb |

**Outcome:** [Idea recorded](../product/ideas.md). Engine integration and listening tests remain future work.
