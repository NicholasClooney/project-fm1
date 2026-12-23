# Stone Age Online music: rebuild log

Running log of the work on rebuilding the game's music as notes and instruments.
Kept by Claude while working with Nicholas on 2026-12-23 (times are Europe/London).
Everything here is measured by code. Claude cannot hear audio, so every "sounds like"
claim comes from Nicholas, and every number comes from the scripts in `scripts/`.

## Ground rules Nicholas set

- Work only on his 10 shortlisted tracks: sabgm_s1, b0, b1, t0, t1, f0, f1, d0, d1, d2.
- Do not look at the existing transcription research in the FM1 project. Come up with
  own ideas. (At 12:37 he allowed the FM1 simulator folder only.)
- Start with one simple track as a listening test. Claude chose t1.
- The other nine tracks wait for his go-ahead.

## Timeline and the feedback loop

| Time | What happened |
| --- | --- |
| 09:42 | Nicholas asks for the music to be decoded into instruments and MIDI. |
| 10:02 | He attaches the 10 tracks as WAV files. |
| 10:03 | He asks for one simple track rebuilt first, so he can judge it by ear. |
| 10:35 | t1 v1 delivered: MIDI plus a render through a stock General MIDI sound set. |
| 11:38 | His verdict on v1: about 60% alike. Notes roughly right, tone clearly different. He asks how it was built and whether any similarity measure was used. |
| 11:59 | t1 v2 delivered. |
| 12:18 | His verdict on v2: close to the original, much more than v1. He mentions the FM1 synth and its simulator for the bass. |
| 12:22 | He asks how the result can improve without his input. |
| 12:37 | He says to use the FM1 simulator. |
| 13:04 | t1 v3 delivered. |
| 13:08 | He likes v3 and asks for the pan flute alone. |
| 13:11 | His verdict on v3: 95 to 99% close. Pan flute quality and one of the bassier sounds still slightly off. |
| 13:20 | t1 v3.1 delivered. |
| 13:26 | His verdict on v3.1: bass and pan flute much better. One tone of the first melody, a few seconds after it enters, is a bit off. |
| 13:34 | t1 v3.2 delivered. |
| 13:39 | He corrects himself: the tone he meant is in the part that enters about 9 seconds in, not the mallet melody. |
| 13:43 | t1 v3.3 delivered. |
| 13:46 | He says the bass notes around 30 seconds are a bit off, and confirms the tone at 9 seconds is fixed. |
| 13:48 | He asks for a review page with a timeline for notes, each instrument's notes, and track on/off. Built in a separate task; this work exports stems and a notes file to `review/`. |
| 13:51 | t1 v3.4 delivered. |
| 13:56 | He says v3.4 found the right spot, but the fix is "muddy and also a little bit noisy", and the original there sounds like "a really deeply tuned down keyboard instrument". |
| 14:17 | t1 v3.5 delivered: the bass run moved onto the low keyboard-like instrument. |
| 14:26 | He answers "Sounds right now" for the bass run at 30 seconds in v3.5. |

### What his ear caught and what the data then showed

1. **v1, "tone is off" (11:38).** The data agreed once a tone measure existed: v1 scored 48%.
   The first melody had been taken for an ocarina. It is a struck mallet instrument, and its
   long notes are fast rolls. The stock sound set's drums were far too bright.
2. **v3, "pan flute quality" (13:11).** The tone score could not see this. A direct look at the
   flute's long notes showed the original is two voices a few Hz apart: the loudness of the
   fundamental swings about 15 dB at 3.3 to 3.7 times a second, and the third overtone swings
   three times faster. Claude's flute was one steady voice. It also started about 20 ms late
   and without the small accent, and its even overtones were about 10 dB too strong.
3. **v3, "one of the bassier sounds" (13:11).** The data could not single one out. The riff
   notes lacked their fourth overtone by 5 to 10 dB. Claude first reported the long bass note's
   third overtone as 8 dB too strong, then found a drum partial at the same pitch that
   inflated that figure.
4. **v3.1, "one tone of the first melody" (13:26).** Pitches and timing all matched within a
   few cents. The long rolled D was about 3 dB too loud, and in the original its bright ring is
   two partials about 65 Hz apart where Claude had one.

5. **v3.2, "the instrument that starts around 9 seconds in" (13:39).** Bar 5 starts at 9.6 s, where
   the bass enters. The bass notes of bars 5 and 6 matched. The tone that did not was the long low G
   that starts at 12.9 s in bar 6 and returns in bars 8, 10 and 12. In the original it is one smooth
   note that fades over the rest of the bar, with a quick small upward scoop at its start and a strong
   fourth overtone. Claude had built it from three separate string notes with a chorus wobble.
   Also note: Claude first guessed he meant the mallet's rolled D and "fixed" that in v3.2. That
   change was backed by measurement (3 dB too loud) and was kept, but it was not what he heard.

6. **v3.3, "bass notes around 30 seconds" (13:46).** 30.0 s is bar 13, beat 2, just before the
   five-note riff. The riff's pitches were right. Three things were not: every original bass note
   starts about a semitone flat and slides up within about 90 ms (Claude's started on pitch); the
   D of the riff started and ended slightly late; and the B and the second A were 2 to 3 dB too loud.
   He also confirmed that the v3.3 fix at 9 to 13 seconds was the tone he had meant.

7. **v3.4, "muddy and a little bit noisy ... a deeply tuned down keyboard instrument" (13:56).**
   His description was right, and it named the instrument before the data did. What the data showed
   once asked the right question:
   - The run's notes fade slowly (about 6 to 20 dB per second) exactly like the long low G that he
     had already confirmed in v3.3, and the run's G2 has the same unusual overtone pattern as that
     long G (4th overtone stronger than the 3rd). So the run, the short low D after each bar start
     and the long G are one instrument. Claude's FM bass voice held every note at a steady level.
   - Mud, cause 1: Claude's first two run notes started about 50 ms late (at beats 2.38 and 2.58).
     The original is on the swung 16th grid: 2.30, 2.50, 2.80, 3.00, 3.30.
   - Mud, cause 2: the v3.4 "slide" took about 90 ms, most of a 120 ms note. In the original each
     note starts a few semitones low, stays there about 10 ms and then snaps up to pitch within
     about 30 ms in all. Low notes dip more (A1 about 6 semitones) than higher ones (G2 about 1.5).
   - Noise: the FM bass voice (feedback 7) put a buzz and a click on every note. Above 900 Hz the
     low parts carried -35 dB of their energy in v3.4 and -70 dB in v3.5.
   - A "G2" at beat 2.3 of bar 20 turned out to be a drum already present in the drum layer; removed.
   Why the data had not shown this earlier: the tone score averages 23 ms frames over all bands, and
   Claude had only compared steady overtone levels, which already matched. Fade over time, start
   timing to 10 ms and the first 30 ms of each note were never compared until he pointed there.

### Mistakes Claude made and corrected

- v1: read one low G's overtones as a chord of string notes.
- v1: called the first melody an ocarina. It is a mallet instrument.
- v2: heard "notes" at steps 10 and 12 of the low G that were drum hits near the same pitch.
- v3 report: said the pan flute "seems to lack breath noise". A check against a drum-only bar
  showed the noise was just the drums. Corrected in the v3.1 report.
- Bars 13 to 20 bass: until v3, a five-note riff and a low D in every bar were missing.

## Scores per version (Claude's own measures)

Tone score: distance between loudness in 80 pitch bands, 100 times a second. 100% is the
original against its own repeated bars, 0% is the original against other shortlist tracks.
Note match: correlation of pitch-class energy over time.

| Version | Tone, all | Bars 5-8 | Bars 9-12 | Bars 13-20 | Note match, all |
| --- | --- | --- | --- | --- | --- |
| v1 | 48% | 36% | 41% | 68% | not kept |
| v2 | 89% | 75% | 65% | 73% | 0.76 |
| v3 | 98% | 103% | 84% | 79% | 0.92 |
| v3.1 | 98% | 103% | 84% | 79% | 0.91 |
| v3.2 | 98% | 103% | 84% | 79% | not re-run |
| v3.3 | 99% | 104% | 85% | 79% | 0.93 in bars 5-12 |
| v3.4 | 99% | 104% | 85% | 79% | 0.88 in bars 13-20 (0.85 in v3.3) |
| v3.5 | 98% | 103% | 85% | 78% | 0.88 in bars 13-20, 0.94 in bars 5-12 |

Caveats that matter when reading these:

- From v2 on, the drums are slices cut from the original's own drum-only bars, so bars 1-4 and
  21-28 score about 100% by construction.
- From v3 on, percussion above 1 kHz in bars 5-12 is cut from the original's bars 7-8, so the
  103% in bars 5-8 is partly by construction too.
- The tone score stopped moving after v3 even though Nicholas heard clear gains in v3.1.
  It is blunt about slow beating, attack shape and single notes.

## What t1 turned out to be

- 44.1 kHz stereo, 67.2 s, 28 bars of 4/4 at 100.03 BPM, swung 16ths (about 60%).
- Bars 1-4 drums only. Bars 5-12 add bass, and from bar 9 the mallet melody. Bars 13-20 have
  the pan flute, strings and a busier bass. Bars 21-28 drums only with extra layers.
- **Bass:** a low E that slides up about 6 semitones into pitch, then a short D, every bar.
  In bars 13-20 the second half of each bar has a quick riff: A B A D A in odd bars, and the
  same shape on G in even bars (G A G D G, with a variation in bar 16).
- **Melody 1:** struck mallet, xylophone-like. Triplet 8ths B C# B A G# B A F# E, then a D
  rolled at 32nd notes. Bar 12 rolls a G. Overtones near 3.04x and 5.4 to 5.8x the pitch.
- **Melody 2:** pan-flute-like, two voices a few Hz apart, odd overtones dominant.
- **Low keyboard-like note:** a long G in bars 6, 8, 10 and 12 that fades over the bar (overtones
  about 0/-9/-14/-12/-17 dB, fading 9 to 13 dB a second). Instrument not identified.
- **Strings:** a D drone with A, B and higher notes on top in bars 13-20.
- **Drums:** tabla-like low drum that glides up, a swooping drum, a ringing drum tuned to C,
  congas, hats, shaker, a low thump from bar 13.

## How each version was built

- **v1:** MIDI written by `gen_t1.py`, rendered with fluidsynth and a General MIDI sound set.
- **v2:** own renderer (`render2.py`). Drums are slices of the original. Tonal parts are
  additive synths whose overtones and envelopes were set from measurements.
- **v3:** automatic fitting. `fit3.py` fits tone settings and per-note loudness against the
  original's mel spectrogram. `abs.py` matches overtone levels per pitch. `drummask.py` trims
  the drum layer per step. `fit4.py` refits loudness. The bass is played on the FM1 simulator
  with a voice found by search (`fmpitch.py`, `fmbass.py`, `fmbass_render.py`).
- **v3.1:** pan flute rebuilt as two beating voices (`leadfix.py`). FM1 bass voice refitted
  with key scaling so lower notes are brighter (`fmbass2.py`).
- **v3.2:** mallet roll level and overtones corrected by comparing the mallet part alone with
  "bars with melody minus the same bars without" (`rollcheck2.py`).

- **v3.3:** the long low G of bars 6, 8, 10 and 12 moved to its own keyboard-like part: one voice,
  overtone levels and fade rates fitted by `keyfit.py` against "bar with the note minus drum-only bar 4".

- **v3.4:** bass riff timing and loudness corrected; every bass note that is not a big bar-start
  slide now uses a "small slide" copy of the FM1 voice (pitch envelope rates 44,99,99,0 and levels
  50,50,50,46). `export_version.py` writes the listening files and the review export.

- **v3.5:** `bassdecay.py` measures how each bass note fades and starts (narrow-band demodulation
  at single overtones, 5 ms steps, against the drum-only bars). `keyriff.py` holds the per-pitch
  overtone tables and scoop settings for the low keyboard-like instrument and sets each run note's
  loudness from the original. The FM1 voice now plays only the bar-start notes (`fmbass_render.py
  ... small scooponly`), unchanged from v3.3. In the MIDI file the run is on the "Low keyboard"
  track; that track's velocities are scaled by one fixed factor so the loudest note stays under 127.

## The FM1 simulator

- Source: `lib/fm1-core` of the project-fm1 repository (only that folder was fetched; the
  research folders were not opened). It wraps the msfa DX7 engine.
- On Linux its build script needs three extra includes. Built here with:
  `c++ -O2 -std=c++14 -shared -fPIC -w -include stddef.h -include stdint.h -include string.h -o build/libfm1emu.dylib *.cc`
  (source left unchanged).
- The simulator ignores pitch bend, so the notes that slide up use a "scoop" copy of the voice
  with a pitch envelope, and the other notes use a "plain" copy.
- Bass voice v3.1 (algorithm 5): see `settings/fm_bass2_4.json`, `settings/fm_pitch.json` and
  the `.vced` files. Not tried on the real FM1.

## Where things are

- `t1/`: every delivered audio file, MIDI file and FM1 voice file, all versions.
- `scripts/`: every script. They expect the working folder `/home/user/sa` with the original
  WAVs in `audio/` and outputs in `out/v/`; paths need changing to run elsewhere.
- `settings/`: fitted settings per stage (`fit3.json` ... `mal3.json` is v3.2, `v33.json` is v3.3, `v34.json` is v3.4, `v35.json` is v3.5), FM1 voice
  search results, the measured bass target.
- `midi/`: the note files the renders were made from (`t1_notes13.mid` is current).

- `review/`: for the review page: one audio file per part, the original, the full mix and
  `t1_notes.json` (per part: each note's start, length, pitch, loudness; bar start times; version).
  Re-exported for each new version by `export_version.py`.

- `review/v3_4/`, `review/v3_5/`: the same review files kept per version; `review/` itself holds the latest. `t1_notes.json` now names each drum note.

## Open questions on t1
- Whether the bar-start bass notes (wide slow scoop) are the same keyboard-like instrument too. Their overtones and fade look alike, but they were left on the FM1 voice in v3.5 because he had accepted them.
- A matching FM1 patch for the keyboard-like instrument has not been fitted.

- Extra treble in the original during the rolled notes: mallet stroke noise or a percussion
  layer? Not settled.
- Exact timing of the bass riff (it does not sit on the swing grid).
- Drum parts in the MIDI are still approximations; the audio uses slices of the original.
- Upper string notes in bars 13-20.


## Which other tracks share t1's instruments (survey, 14:28 to 15:00)

At 14:28 he said: use t1 as the base, analyse the other songs for shared instruments, and start
with the song that uses the most of t1's instruments.

| Track | Length | Bar length | t1 drum sounds found | Best drum match | Pan-flute-like held notes | Mallet-like strikes |
|---|---|---|---|---|---|---|
| t1 (base) | 67 s | 2.399 s | 30 | 1.00 | 3.7 s (4 notes) | 23 |
| t0 | 71 s | 2.45 s | 19 | 0.90 | 1.2 s strict, 2.6 s loose | 1 |
| f0 | 114 s | 2.397 s | 15 | 0.98 | 0 strict, 2.0 s loose | 8 |
| d1 | 69 s | 2.14 s | 7 | 0.82 | 0 | 0 |
| f1 | 73 s | 2.03 s | 7 | 0.84 | 0 strict, 4.1 s loose (two A5 notes) | 4 |
| b0 | 48 s | 1.875 s | 5 | 0.70 | 0 | 9 |
| s1 | 29 s | 1.71 s | 0 | 0.48 | 0 | 5 |
| b1 | 59 s | 3.2 s | 0 | 0.52 | 0 | 3 |
| d0 | 82 s | 2.47 s | 0 | 0.37 | 0 | 1 |
| d2 | 85 s | 2.66 s | 0 | 0.54 | 0 strict, 5.3 s loose | 0 |

How each column was measured, and how far to trust it:
- **Drum sounds (`drummatch.py`), strong.** Every hit in t1's drum-only bars was cut out (140 ms)
  and slid over each track as a normalised waveform correlation, above 300 Hz only (below that, a
  low drum correlates with any bass note; the first run without the filter was misleading). A
  "sound found" is a hit that matches at 0.55 or more at least 4 times. A match of 0.9 or more
  means the very same recorded sample at the same pitch.
- **Pan flute (`flutecheck.py`), medium.** t1's flute is two voices a few Hz apart, so a held note
  pulses at about (2.69 + 0.00109 f) Hz and its 3rd overtone at three times that. "Strict" needs
  both; "loose" needs only the first. On t1 it fires only where the flute plays.
- **Mallet (`tonalmatch.py`), weak.** Needs an overtone at 3.00 to 3.06x, a bright one at 5.36 to
  5.86x and almost no 2nd overtone. On t1 it finds 23 of about 79 strikes and still fires about 8
  times a minute on drums, so counts under about 10 a minute mean nothing.
- **Low keyboard / bass and strings: not measured.** Two automatic detectors (`tonalmatch.py`
  "low keys" and `lowcheck.py`) failed their check on t1 itself and were dropped.

Ranking: t0 first (most drum sounds plus flute-like notes), then f0, then d1 / f1 / b0, then the
four with no shared drum sounds. Next track to rebuild: t0.


## t0, automatic first version (v1, about 15:05)

- **Structure:** 29 bars of 107980 samples (2.4485 s, 98.02 BPM), the same 60% swung 16ths as t1.
  Bars 1 to 4 are drums only (bar 29 repeats bar 1 for the loop), then three 8-bar sections
  (5-12, 13-20, 21-28), each a 4-bar phrase played twice.
- **Drums:** t0's own drum-only bars 1 to 4, reused for every bar (`autobuild.py` picks the best
  matching intro bar per bar: mostly bar 3, bar 4 at the phrase ends 12, 20, 28). Sections 13-28
  have about 2 dB more treble percussion than the intro; not rebuilt yet.
- **Notes (`autobuild.py`):** follow every steady spectral peak of "original minus drum layer",
  group peaks that start together at whole-number ratios into notes, keep each note's pitch,
  loudness curve and overtone levels. Parts are split by pitch range only (below C3, C3-B3, C4-B4,
  C5-B5, C6 and up); each part has an overtone table per pitch (medians over its notes).
  This is closer to a resynthesis than to a real transcription: the audio uses about 5000 note
  fragments, the MIDI and review note list only the roughly 800 clearer ones.
- **Lead (bars 5-12):** G5 (2 beats) F5 E5 | F5 | F5 E5 D5 | E5, twice, ending on a C chord. Its
  2nd overtone is 16 dB stronger than its fundamental, so it sounds an octave up (G6), and it
  gets a vibrato of about 6.5 Hz after roughly 0.7 s. That is NOT t1's two-voice pan flute (which
  pulses at 3.3-3.7 Hz from the start), so the survey's "flute-like" hits in t0 were this lead.
- **Score (`score2.py`, new scale: 0% = the drum layer alone, 100% = the original against its own
  repeat of the section):** first build 36%, with truer loudness and per-note loudness curves
  52%, with a lower note threshold and an echo 69% (bars 5-12 58%, 13-20 74%, 21-28 76%).
  This scale is not comparable with t1's tone score.
- **Open:** real instruments per part (lead flute/whistle, chords in 13-20, the note cluster
  around Ab5-A6 in 21-28), extra treble percussion in 13-28, drum notes as MIDI.


## t0 v2, rebuilt the t1 way (16:06 to about 16:35)

**His reaction to v1 (16:05, 16:06):** "ewwww t0 terrible why?! why didn't we get the good results
like t1?" and "why didn't we do what worked for t1 and used the scoring system to improve yet?"

**What had gone wrong with v1:** Claude took a shortcut. v1 was an automatic resynthesis (about
5000 note fragments from spectral peaks, parts split by pitch range), scored once on a new ad-hoc
scale. No instrument was identified and the score-driven loop was never run.
A second lesson came out afterwards: on t1's own tone scale (`tone2.py`), that terrible v1 scores
80% / 80% / 86% for the three sections. **The tone score does not hear "watery fragments".** It can
rank versions of the same kind of model, but a high score alone proves nothing.

**v2, section by section** (`t0lib.py`, `t0notes.py`, `t0try.py`, `t0fit.py`, `t0fitnotes.py`):
- **Bars 5-12, lead:** 16 notes written by hand from `leadscan.py`. One flute-like voice whose 2nd
  overtone is the loudest (so it sounds an octave up), tuned +4 cents, vibrato 4.8 Hz +-30 cents
  that starts 0.58 s into a note, legato inside a bar, the phrase's first note starts a semitone
  high for 70 ms. Drums plus this one voice: 91-92% (drum layer alone: 53%).
- **Bars 13-20:** the melody is a struck, ringing instrument: fundamental, plus overtones at 2x
  (-19 dB), 4.02x (-23), 7.03x (-21) and 10.1x (-27), fading about 20 dB/s. Bar-instrument ratios,
  so "marimba-like" (t1's mallet was xylophone-like, 1 : 3.04 : 5.x). Notes come from `onsets.py`
  (sudden rises per semitone, minus what the drum-only bars show), and each note's loudness from a
  non-negative fit against the original (`t0fitnotes.py`), as t1's fit3 did.
  - The scoring loop, left free, pushed the overtones 10 dB too bright and the ring three times
    too long (score 76%): it was using the marimba to imitate other sounds. The tone is now held
    to what single notes measure and the loop only sets loudness and echo.
  - A treble percussion on every beat was missing; the percussion-only bars 21-24 have the same
    one (envelope match 0.9), so above 3 kHz the drum layer of bars 13-20 comes from bars 21-24.
  - Score: 34% drum layer alone -> 77% with 293 notes of -18 dB and louder. Only about 53 notes
    are loud melody notes; the rest are quiet and partly stand in for detail not yet identified
    (keeping only the 53 gives 54%, keeping all 459 fitted notes gives 81%).
- **Bars 21-28:** bars 21-24 are percussion only (drums, a rattle, an extra low drum), so they are
  used as the drum layer for bars 21-28, like t1's drum-only bars. Bars 25-26 add a soft line
  Eb6 (held, pulsing about 4 times a second) C6 G5 F5 E5 C5. That pulse fits t1's two-voice pan
  flute (expected 4.05 Hz at Eb6), but v2 still plays it on the marimba-like voice. Open.
- **Scores on t1's scale:** bars 5-12 92%, bars 13-20 77%, bars 25-28 109% (the drum layer alone
  already gives 108% there, so the score says nothing about the soft melody).


## Stop and handover (16:40)

**His words (16:39):** "question is it completely recomposed with instruments or some are reusing
parts? and where does the vocal comes from" and "don't work on it anymore. planning to transit to
Claude code sessions so hand over to fm1 project while we chat".

- Answered: in both tracks the drums and percussion are slices of the original recording; every
  pitched part is recomposed on instruments built here. No vocal was added. The likeliest thing to
  sound like one in t0 v2 is the built lead of bars 5 to 12 (a pure tone with a late, slow vibrato);
  the other possibility is a voice inside the original's own drum bars. Not checked against his ear.
- All decoding work stopped at t0 v2. f0 and the other seven tracks were not started.
- `stone-age-music-handover.zip`: this log, `HANDOVER.md`, all scripts, settings, MIDI, note lists,
  three working audio files and `restore_workdir.sh`. The restore was tested once in a clean folder
  on Linux: t0 v2 re-scored to the same figures and t1 v3.5 re-rendered sample for sample.
  `HANDOVER.md` lists every file that contains the game's own audio.
