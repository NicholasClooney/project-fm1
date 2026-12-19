# StoneAge scene styles

Across all 26 mixes, battle has the fastest and most consistent attacks, town is the brightest of the four playable scenes and dungeon leaves the most space. Field varies widely. The original field example overstated how much the volume usually swells.

## Listening guide

Each track has equal weight in these means ± population standard deviations. Range is the difference between the 90th and 10th percentile RMS levels within each track. The [profile](../../profiles/stoneage.json) also gives minima and maxima.

| Manifest kind | Tracks | BPM | Attacks/s | Median centroid Hz | Range dB | Chord changes/min |
|---|---:|---:|---:|---:|---:|---:|
| Town | 8 | 113 ± 26 | 5.13 ± 1.48 | 2182 ± 371 | 10.3 ± 3.1 | 43 ± 9 |
| Field | 4 | 112 ± 7 | 5.30 ± 2.87 | 1970 ± 406 | 8.4 ± 4.3 | 35 ± 9 |
| Battle | 6 | 145 ± 17 | 5.88 ± 0.36 | 1873 ± 726 | 7.4 ± 1.7 | 46 ± 13 |
| Dungeon | 4 | 105 ± 13 | 4.22 ± 1.00 | 1310 ± 346 | 7.9 ± 2.0 | 25 ± 9 |
| Theme | 1 | 92 | 6.11 | 2485 | 6.6 | 39 |
| Jingle | 3 | 131 ± 15 | 5.06 ± 1.30 | 1858 ± 175 | 23.2 ± 11.1 | 52 ± 17 |

- **Town.** Bright, high notes stand out over a bouncing low part. Try mallets and vary the pace between locations.
- **Field.** A similar pulse supports both sparse and busy passages. Leave gaps for a reed line to swell over sustained chords.
- **Battle.** Attacks come thick and fast even when the tone gets dark. Try short brass accents and a low, steady pulse.
- **Dungeon.** The darker sound and slow chord movement leave room for isolated bells over a drone.
- **Theme.** The single login track has a slow pulse with a bright, busy surface. One sample gives no evidence of consistency.
- **Jingle.** Short bursts with sharp changes in level suggest a quick flourish and a clear stop. Silence near the ends can exaggerate dynamic range.

## Reading the profile

The [engine](../technical/stoneage.md) uses t1, f0, b0 and d2 for town, field, battle and dungeon. Town and battle also have a separate `track` object for the loop only. The raw mix estimates (99.38 and 107.67 BPM) are retained. Onset autocorrelation peaks at 0.30/2.40 s and 0.1875/1.50 s support 100 and 160 BPM in 4/4. Town starts at 9.598277 s, battle at zero.

For these two tracks, combine Basic Pitch below MIDI 55 with upper notes from a 240 Hz high-pass filter. This reduces bass masking without Demucs weights. D major and G minor are working interpretations of the detected pitches. Overtones and voice switches can exaggerate leaps. Track histograms include every observed bar and chord triple, without ordering. The advice below about keeping only repeated patterns applies to aggregates.

All six kinds have an `aggregate` object. Numeric mix fields are means, with matching `std_min_max` entries in that order, component by component for vectors. Note statistics pool detections, so longer or denser tracks count more. No intervals or patterns cross tracks.

| Statistic | Confidence and interpretation |
|---|---|
| Track count and duration | High. Group by manifest kind, include intros and play the loop once. |
| Centroid and RMS | High for these 22.05 kHz mixes. Brightness above 11 kHz is unavailable. RMS includes quiet tails. |
| Attacks/s | Medium. Percussion counts and simultaneous attacks merge. |
| BPM | Medium for longer pieces, low for jingles. Half and double time are plausible. |
| Dominant MIDI | Medium for the strongest CQT bin, often bass. Like centroid, excludes frames over 40 dB below peak RMS. |
| Section lengths | Low. Chroma contrast uses four seconds each side. Clips under eight seconds count as one section. |
| Key and degree counts | Low. Rank keys by appearances in track top twos, breaking ties by mean correlation over appearances. Count lead pitches 0–11 semitones above each track's winning tonic modulo 12. |
| Chord changes, qualities and root moves | Low. Two-beat chroma templates overcall sus4 on open fifths. Average quality fractions including zeros. Rank moves by appearances in track top threes. |
| Note durations | Medium to low. Basic Pitch can split held tones or miss quiet ones. Durations and phrases use estimated beats. |
| Lead and bass ranges | Low. Bass uses notes below MIDI 48. Lead takes the highest new note ≥55 per sixteenth slot. These are register proxies in a full mix. |
| Intervals and phrase lengths | Low. Count signed semitone steps within lead runs separated by at least one beat of rest. Single notes count as runs. Voice switches inflate leaps. |
| Bar patterns | Low. Assume 4/4 from time zero at fixed BPM. Each x marks any attack in a rounded eighth slot, dots mark gaps. Only complete bars count. Phase may drift. |
| Chord triples | Very low. In two-beat windows score major/minor triads by summed note overlap, requiring root and third. Break at ties or missing matches and collapse repeats. Roots use tonic-relative semitones, M major and m minor. |

Bar and chord tables keep up to five patterns seen at least twice. Empty tables mean insufficient repetition. For example, field's 0m 7m 0m occurred seven times, while battle had only 14 candidate triples and none repeated. Use these as hints for original compositions.

## Reproduce

Copy the [survey](game-music-survey.md) music directory including manifest.json into ignored scratch storage. Run from experiments/stone-age-fm. The script uses the mix analyzer and Basic Pitch ONNX on CPU, with setuptools pinned for resampy. Only summary statistics go to stdout.

```sh
mkdir -p scratch
cp -R ~/Source/Projects/projects-stone-age/client/assets/legacy/music scratch/
uv run --python 3.11 --with basic-pitch --with onnxruntime --with 'numpy<2' \
  --with 'setuptools<81' python -I tools/analyze_stoneage.py ../../scratch/music > ../../scratch/profile.json
```

Check the four playback references before replacing the profile and run `uv run python -m unittest`. Keep audio, stems and transcriptions out of Git.
