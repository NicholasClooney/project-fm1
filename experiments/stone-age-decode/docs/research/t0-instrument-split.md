# t0 instrument split

What plays in `sabgm_t0`, for the user's ear before any t0 rebuild. Eight instruments: a deep tuned drum, a hand drum set, a triangle, a shaker, a flute-like lead, a pulsing struck melody, a plucked string and vocal-like whoops. The first inventory (2026-12-23, M91) listed ten; the user's 8 ear markers of the same day are the ground truth and two rows were merged into others ([marker check](#marker-check)).

Everything here is measured, not heard: the agent cannot listen. Names are best guesses for the user to confirm or correct against the clips. Nothing in t0 v2 was changed.

## Clips

`~/Desktop/stone-age-listen/t0-instrument-split/`: 26 clips as wav and m4a, with `index.md` and `index.html` (a page with a player per clip). Per instrument: the original where it is clearest, then a Demucs stem or a band-limited cut. All of it is game audio and stays local. The clip names keep the first inventory's ten numbers.

Source: the game's lossless `sabgm_t0.wav` (`scratch/stoneage-orig/` in the main checkout: 22050 Hz, 8-bit, noise floor about -48 dB), resampled to 44.1 kHz for the tools. It holds nothing above 11 kHz, and its 8-bit hiss is audible in the quiet stem and band-limited clips. The first measurements used the ogg-derived copy in `scratch/stoneage/`; the two line up sample for sample (correlation 0.999) and the key figures repeat within 1 dB on the lossless file.

Rebuild them from this folder (`<t0_44k.wav>` is the lossless file resampled to 44.1 kHz):

    uv venv --python 3.11 scratch/venv
    uv pip install -p scratch/venv/bin/python numpy scipy librosa soundfile matplotlib torch==2.5.1 torchaudio==2.5.1 demucs
    scratch/venv/bin/python -m demucs -d cpu -n htdemucs_6s -o scratch/m91/demucs <t0_44k.wav>
    scratch/venv/bin/python -I tools/t0_instrument_clips.py <t0_44k.wav> scratch/m91/demucs/htdemucs_6s/t0_44k ~/Desktop/stone-age-listen/t0-instrument-split

- Separation tool: Demucs 4.1.0 from PyPI (`demucs`, the author's own project, uploaded 2026-07-11), model `htdemucs_6s`, weights fetched by Demucs itself. `-d cpu` is needed: the default Apple GPU path fails with "Output channels > 65536 not supported".
- Subtracting one bar from another does not isolate anything here: the best bar pair cancels by only 7 dB, so stems and band filters were used instead.

## Structure

29 bars of 2.4485 s (98.02 BPM, swung 16ths). Bar n starts at (n - 1) x 2.4485 s.

| Bars | Time | What plays |
|---|---|---|
| 1 to 2 | 0.0 to 4.9 s | deep drum, hand drums, triangle (first at 2.16 s) |
| 3 to 4 | 4.9 to 9.8 s | adds the shaker (first stroke 5.22 s); bar 4 is the drums' fill bar |
| 5 to 12 | 9.8 to 29.4 s | adds the flute-like lead (9.79 s); it ends on a held C5 from 28.16 s |
| 13 to 20 | 29.4 to 49.0 s | adds the struck melody and the plucked string (both 29.38 s); the shaker adds strokes on the beat |
| 21 to 28 | 49.0 to 68.6 s | adds the whoops (48.97 s); deep drum busier; struck line in bars 25 to 26; no plucked string |
| 29 | 68.6 to 71.0 s | bar 1 again for the loop |

The percussion is a four-bar phrase, not a one-bar loop: the hand drums play bars A A B C (bars 3, 7, 11 match each other at 0.92 to 0.95; bars 4, 8, 12 at 0.83 to 0.87; spectrogram correlation in 150 to 500 Hz), and the deep drum adds hits in bars 4, 12, 20 and 28.

## Inventory

| # | Instrument (best guess) | Enters | Bars | Role | Evidence | Confidence |
|---|---|---|---|---|---|---|
| 1 | Deep tuned drum that works as the bass line (user: "deep" drum) | 0.00 s | all | bass | One note per beat, the same in bars 1 to 19: B1 (63 Hz), G1 (49), Bb1 (58), F1 (43), then a short D2 (72) pickup. Fundamental plus a 2nd overtone, upward pitch slides. Extra B1 hits in bars 4, 12, 20 and 28 (around beats 1.5 and 3). In bars 21 to 27 it adds B1 hits between its usual notes and is 1.3 dB louder below 120 Hz. | pitched low line: high; that the busier bars 21 to 27 are the same drum: medium |
| 2 | Hand drum set, conga and bongo type (user: hand drum) | 0.00 s | all | rhythm | 16 hits a bar on the swung 16ths, four-bar phrase A A B C. Ringing tones near 215, 300, 366 and 517 Hz, low thumps, a bright slap near 750 to 830 Hz and thin ticks. Bar 4 adds slap strokes at 7.67, 7.96, 8.57 and 9.65 s; their spectra match the slap on beats 3.5 and 4.5 of bar 1 at 0.8. | several drums played as one part: high; each drum's name: low |
| 3 | Triangle or small bell (user: triangle) | 2.16 s | all, beat 4.5 | rhythm, colour | Thin steady partials at 3115, 5500 and 8550 Hz for about 0.3 s. A longer one rings from the start of bar 26. | that it exists: high |
| 4 | Shaker (user: shaker) | 5.22 s | 3 to 28 | rhythm | Noise above 5 kHz with a slow start. Bars 3 to 12: between the beats (1.5, 2.5, 3.5, 4.5), loud on 2.5 and 4.5. First stroke 5.22 s, 9 to 15 dB over the same place in bar 1; first loud stroke 5.84 s, 28 dB over. Bars 1 to 2 have none. From bar 13 it also plays on every beat (10 to 15 dB up there) and keeps that to bar 28. From bar 21 its accents are 3 dB louder; the first inventory's "rattle bursts" are these. | shaker from bar 3: high; the on-beat strokes from bar 13 being the same shaker: medium |
| 5 | Flute-like lead, whistle or ocarina type (user marker 5, unnamed) | 9.79 s | 5 to 12 | melody | G5 F5 E5 F5, E5 D5 E5, twice. 2nd overtone 6 to 13 dB above the fundamental. Slow start (about 100 ms), first note of a phrase slides in from a semitone above, vibrato 4.9 Hz of +-20 cents that starts late. Tuned +7 cents. At 28.16 s its E5 stops and a steady C5 starts in the same instant, held to 29.27 s: taken as its last note. That C5 has its 3rd partial strongest, which the higher notes do not, so the first inventory listed it as a separate "held C tone". | one blown-type voice: high; the held C5 belonging to it: medium |
| 6 | Struck mallet with a pulse, vibraphone or soft marimba type (user marker 6, unnamed) | 29.38 s | 13 to 20; 25 to 26 | melody | C6 Bb5 G5 F5 E5 C5 in bars 13 to 14. Nearly a pure tone: 2nd overtone -20 dB. Starts in 15 ms with a 5 to 9 dB strike peak, then pulses about 4.8 times a second while fading about 12 dB/s. Bars 25 to 26: Eb6 held 1.2 s, C6 Bb5 and down to a long C5, same strike peak and pulse. | struck and pulsing: high; bars 25 to 26 being the same instrument: medium |
| 7 | Plucked string, bright guitar or harp type (user: a string being twanged, like fluffing cotton with a bow) | 29.38 s | 13 to 20 | chords (broken) | Straight eighth notes, not swung: Bb3 C4 F4 E4 C4 Bb3 F3 Ab3, then Bb3 C4 F4 E4 C4 F4 G5 Bb3. Overtones 1 to 7 all strong, each note fades 20 to 40 dB/s. Demucs puts it alone in its guitar stem. | plucked string: high; which one: low |
| 8 | Vocal-like whoops (user: voice) | 48.97 s | 21 to 28 | rhythm, colour | See below. | where it is: high; what it is: low to medium |

Drum hits were not sorted into single instruments; that needs the per-hit work M90 is doing for t1. `06_hand_drums_hits_one_by_one` plays bar 1's 16 hits apart so the user can name them.

## Marker check

The user marked t0 by ear on 2026-12-23 (`scratch/user-notes/t0-v2-markers-2026-12-23.txt` in the main checkout, local only) and thought it has fewer than ten instruments. Each marker was checked against the lossless file. Four of the clicks (markers 2, 3, 5 and 8) sit 0.11 to 0.13 s before the event they mark.

| Marker | User's note | What starts there | Verdict |
|---|---|---|---|
| 1, 0:00.00 | two drums, one deep, one like a hand drum | deep tuned drum and hand drum set, both from the first sample | agrees: two parts |
| 2, 0:02.04 | like a triangle | the 3115 / 5500 / 8550 Hz ping, first at 2.16 s, then on beat 4.5 of every bar | agrees: new instrument |
| 3, 0:05.73 | shaker, "clicked a few seconds late" | shaker: first soft stroke 5.22 s (bar 3, beat 1.5), first loud stroke 5.84 s | new instrument. The click was not late: it is 0.1 s before the first loud stroke, 0.5 s after the first soft one. The first inventory wrongly had the shaker start at bar 13 |
| 4, 0:07.71 | another hand drum, or the same? | bar 4, the fill bar: extra slap strokes from 7.67 s and two extra deep-drum hits | same hand drums, new phrase. No new instrument |
| 5, 0:09.66 | (none) | a drum pickup at 9.65 s, then the flute-like lead at 9.79 s | new instrument: the lead |
| 6, 0:29.18 | (none) | the struck melody's first note, C6 at 29.38 s. The held C5 ends at 29.27 s and a drum pickup sits at 29.1 s | new instrument: most likely the struck mallet; not certain which of these the click meant |
| 7, 0:29.61 | a twanged string | plucked string: first note 29.38 s, second 29.69 s | new instrument |
| 8, 0:48.85 | voice | whoops from 48.97 s | new instrument |

So the audio supports eight instruments: seven of the markers start one (marker 1 starts two) and marker 4 is a new phrase. Against the first inventory of ten: "rattle bursts" are the shaker's accents, the "held C tone" is taken as the lead's last note, and the shaker starts ten bars earlier than listed.

Found beside the markers, none of them clearly a new instrument:

- 28.16 s: the held C5 (above). Lead's last note or a pad: the user's ear decides.
- 29.38 s: the shaker starts playing on the beats as well. Same shaker or a second high sound.
- 48.97 s: the deep drum gets busier until bar 27. Same drum or a second low part.
- 63.66 s: the longer triangle ring at the start of bar 26, carried over from the first inventory and not re-measured.

Snippets for each doubtful spot are in `~/Desktop/stone-age-listen/t0-marker-check/` (18 m4a files and `index.md` with the question for each). Rebuild them with:

    scratch/venv/bin/python -I tools/t0_marker_check.py <t0_44k.wav> scratch/m91/demucs/htdemucs_6s/t0_44k ~/Desktop/stone-age-listen/t0-marker-check

## The vocal-like sound

- **Where:** bars 21 to 28 only (48.97 to 68.6 s), a two-bar pattern played four times. Bar 21 has single whoops on a rhythm (about eight); the second half of bar 22 has several at once, like a chattering group. Demucs' vocals stem is at -28 dB in each of these bars and below -75 dB in the percussion-only bars 1 to 4.
- **What it measures as:** short calls of 100 to 250 ms between F5 and A5 (700 to 890 Hz), each bending up and back down by one to three semitones. Overtones 2 and 3 are within a few dB of the fundamental and the series is clear up to the 8th. No words, no sung line.
- **Most likely:** a cuica, whose rubbed-skin squeak is known for sounding like a voice or a monkey, or a sampled animal or "whoop" call. The overlapping calls in bar 22 favour a sampled group over a single cuica. The user's ear decides.
- **It is in the original.** The handover's first guess, the built lead of bars 5 to 12, is not the source.

### Can it be synthesized?

The user asked on 2026-12-23 how hard it is, and drops it if it is not easy. **Verdict: possible with effort, not easy.** By the user's rule that means drop it, unless the rough sketch already sounds acceptable.

- **Measured on the Demucs vocals stem:** 25 calls in the two-bar pattern (9 in bar 21, 16 in bar 22), 50 to 500 ms long, between 615 and 945 Hz, each gliding up or down by up to 4 semitones. Partials fall off quickly in the stem (2nd -3 dB, 3rd -11 dB, 4th -16 dB); the original shows them up to the 8th.
- **The cheap version:** one FM tone per call (a modulator at the carrier's pitch, index 1.3) with the measured pitch glide. `tools/t0_marker_check.py` renders it as `0m49.0s_vocal_rough_fm_sketch_alone.m4a` and `..._in_mix.m4a`. This is a sketch for the verdict, not a version. It will sound like a synth chirping in the right rhythm, not like a voice.
- **What a convincing one needs:** a pitch glide per note (the calls in bar 22 overlap, so one pitch bend for the whole channel cannot do it), a voice-like formant tone, breath noise and a different shape for each of the 25 calls. Whether the FM1 has a pitch envelope per note was not checked. The faithful route is a sample, which the FM1 cannot play.

## Where t0 v2 went wrong

- **Whoops inside the "drums".** v2 treats bars 21 to 24 as percussion only and uses them as the drum layer for bars 21 to 28, so the whoops play back as part of the drums. It also takes everything above 3 kHz in bars 13 to 20 from bars 21 to 24 (`t0lib.py`, lines 8 to 18), which puts the whoops' upper overtones into bars 13 to 20, where the original has none.
- **Plucked string missed.** v2 has no such part. Its notes were fitted onto the mallet voice (293 notes, about 53 of them melody), which is the main reason the mallet part sounds wrong.
- **Mallet built wrong.** v2's voice has partials at 1, 2, 4.02, 7.03 and 10.1 with a plain 20 dB/s fade. The melody notes measure as a nearly pure tone with a strike peak and a 4.8 Hz pulse; the partials at 7x and 10x probably came from plucked notes sounding at the same time.
- **Bars 25 to 28.** v2 plays the soft line on the same wrong mallet voice and suspected a pan flute. It measures as the struck mallet.
- **Low line.** v2 leaves it inside the drum slices. It is a pitched bass line and could be a part of its own.
- **Lead.** v2's measurements of the lead hold up. Not checked: its level, echo and stereo position.

## Open

- The user's ear on the doubtful spots in the marker check, and on the whoop sketch.
- The user's ear on every name above, starting with the mallet and the plucked string.
- Whether the mallet's pulse is a vibraphone-style tremolo or two voices a few cents apart (the pulse rate per pitch would tell).
- Whether the held C5 at 28.16 s is the lead's last note, and whether the long C5 in bar 26 is the mallet.
- A drum-by-drum list of the loop.
