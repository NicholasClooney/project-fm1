# t0 instrument split

A fresh inventory of what plays in `sabgm_t0`, made on 2026-12-23 (M91) for the user's ear before any t0 rebuild. Ten sounds: a flute-like lead, a pulsing pure-tone struck melody, a plucked string pattern that t0 v2 never had, a low tuned drum that is the bass line, a set of vocal-like whoops in bars 21 to 28, four percussion layers and a held C tone.

Everything here is measured, not heard: the agent cannot listen. Names are best guesses for the user to confirm or correct against the clips. Nothing in t0 v2 was changed.

## Clips

`~/Desktop/stone-age-listen/t0-instrument-split/`: 26 clips as wav and m4a, with `index.md` and `index.html` (a page with a player per clip). Per instrument: the original where it is clearest, then a Demucs stem or a band-limited cut. All of it is game audio and stays local.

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
| 1 to 4 | 0.0 to 9.8 s | hand drum loop, low tuned drum, metal ping |
| 5 to 12 | 9.8 to 29.4 s | adds the flute-like lead; held C tone at the end of bar 12 |
| 13 to 20 | 29.4 to 49.0 s | adds the struck melody, the plucked string pattern and the shaker |
| 21 to 28 | 49.0 to 68.6 s | adds the whoops and rattle bursts; struck line in bars 25 to 26; no plucked string |
| 29 | 68.6 to 71.0 s | bar 1 again for the loop |

## Inventory

| # | Instrument (best guess) | Bars | Role | Evidence | Confidence |
|---|---|---|---|---|---|
| 1 | Flute-like lead, whistle or ocarina type | 5 to 12 | melody | G5 F5 E5 F5, E5 D5 E5, twice. 2nd overtone 6 to 13 dB above the fundamental, so it sounds an octave up. Slow start (about 100 ms), first note of a phrase slides in from a semitone above, vibrato 4.9 Hz of +-20 cents that starts late. Tuned +7 cents. | that it is one blown-type voice: high; exact instrument: medium |
| 2 | Struck mallet with a pulse, vibraphone or soft marimba type | 13 to 20; 25 to 26 | melody | C6 Bb5 G5 F5 E5 C5 in bars 13 to 14. Nearly a pure tone: 2nd overtone -20 dB, a partial at 4x -20 to -29 dB. Starts in 15 ms with a 5 to 9 dB strike peak, then pulses smoothly about 4.8 times a second (10 to 15 dB deep) while fading about 12 dB/s; the note is cut off after about 0.7 s. Bars 25 to 26: Eb6 held 1.2 s, C6 Bb5 and down to a C5 held about 2 s, same strike peak and pulse, even purer. | struck and pulsing: high; vibraphone versus two detuned voices: low; bars 25 to 26 being the same instrument: medium |
| 3 | Plucked string, bright guitar or harp type | 13 to 20 | chords (broken) | Straight eighth notes, not swung: Bb3 C4 F4 E4 C4 Bb3 F3 Ab3, then Bb3 C4 F4 E4 C4 F4 G5 Bb3. Overtones 1 to 7 all strong, a dip at the 8th (a string plucked at one eighth of its length), each note fades 20 to 40 dB/s. Demucs puts it alone in its guitar stem. | plucked string: high; which one: low |
| 4 | Low tuned drum that works as the bass line, tabla-like | all | bass | One note per beat, the same in every bar: B1 (63 Hz), G1 (49), Bb1 (58), F1 (43), then a short D2 (72) pickup. Fundamental plus a 2nd overtone, upward pitch slides between notes. Demucs puts it alone in its bass stem at a constant level. | pitched low line: high; drum versus bass instrument: low |
| 5 | Vocal-like whoops: most likely a cuica (friction drum) or a sampled animal or voice call | 21 to 28 | rhythm, colour | See below. | where it is: high; what it is: low to medium |
| 6 | Hand drum loop, conga and bongo type | all | rhythm | 16 hits a bar on the swung 16ths. Ringing tones near 215 Hz (beat 3), 300 Hz (beat 1), 366 Hz (beat 1.8) and 517 Hz (beat 2.3), low thumps, a bright slap near 820 Hz (beat 4.3) and thin ticks. | several drums: high; each drum's name: low |
| 7 | Shaker | 13 to 28 | rhythm | Noise above 5 kHz on every eighth, louder on beats 2.5 and 4.5. Bars 13 to 28 carry 7 dB more above 5 kHz than bars 1 to 2. | medium |
| 8 | Rattle or clap bursts | 21 to 28 | rhythm | Broad noise bursts from 2 to 11 kHz on beats 2.5 and 4.5, on top of the shaker. | low |
| 9 | Metal ping, triangle or small bell | all, beat 4.5 | rhythm, colour | Thin steady partials at 3115, 5500 and 8550 Hz for about 0.3 s. A longer one rings from the start of bar 26. | that it exists: high; name: low |
| 10 | Held C tone, a pad or the lead family | 12 (beat 3 on); maybe 26 | chord | Steady lines at C5, C6, G6 and C7 for half a bar, no strike, slight wobble. | low |

Drum hits were not sorted into single instruments; that needs the per-hit work M90 is doing for t1. `06_hand_drums_hits_one_by_one` plays bar 1's 16 hits apart so the user can name them.

## The vocal-like sound

- **Where:** bars 21 to 28 only (49.0 to 68.6 s), a two-bar pattern played four times. Bar 21 has single whoops on a rhythm (about eight); the second half of bar 22 has several at once, like a chattering group. Demucs' vocals stem is at -28 dB in each of these bars and below -75 dB in the percussion-only bars 1 to 4.
- **What it measures as:** short calls of 100 to 250 ms between F5 and A5 (700 to 890 Hz), each bending up and back down by one to three semitones. Overtones 2 and 3 are within a few dB of the fundamental and the series is clear up to the 8th. No words, no sung line.
- **Most likely:** a cuica, whose rubbed-skin squeak is known for sounding like a voice or a monkey, or a sampled animal or "whoop" call. The overlapping calls in bar 22 favour a sampled group over a single cuica. The user's ear decides.
- **It is in the original.** The handover's first guess, the built lead of bars 5 to 12, is not the source.

## Where t0 v2 went wrong

- **Whoops inside the "drums".** v2 treats bars 21 to 24 as percussion only and uses them as the drum layer for bars 21 to 28, so the whoops play back as part of the drums. It also takes everything above 3 kHz in bars 13 to 20 from bars 21 to 24 (`t0lib.py`, lines 8 to 18), which puts the whoops' upper overtones into bars 13 to 20, where the original has none.
- **Plucked string missed.** v2 has no such part. Its notes were fitted onto the mallet voice (293 notes, about 53 of them melody), which is the main reason the mallet part sounds wrong.
- **Mallet built wrong.** v2's voice has partials at 1, 2, 4.02, 7.03 and 10.1 with a plain 20 dB/s fade. The melody notes measure as a nearly pure tone with a strike peak and a 4.8 Hz pulse; the partials at 7x and 10x probably came from plucked notes sounding at the same time.
- **Bars 25 to 28.** v2 plays the soft line on the same wrong mallet voice and suspected a pan flute. It measures as instrument 2.
- **Low line.** v2 leaves it inside the drum slices. It is a pitched bass line and could be a part of its own.
- **Lead.** v2's measurements of the lead hold up. Not checked: its level, echo and stereo position.

## Open

- The user thinks t0 has fewer instruments than the ten listed here (2026-12-23). Some rows may be one instrument heard twice; to be settled by listening.
- The user's ear on every name above, starting with instruments 2, 3 and 5.
- Whether instrument 2's pulse is a vibraphone-style tremolo or two voices a few cents apart (the pulse rate per pitch would tell).
- Whether the held C in bar 12 and the long C5 in bar 26 are one instrument.
- A drum-by-drum list of the loop.
