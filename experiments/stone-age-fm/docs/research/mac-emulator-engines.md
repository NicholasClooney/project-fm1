# Mac DX7 emulator engines

Researched 2026-12-18. Status: concluded, engine chosen and wired in as `lib/fm1-core/emu.py`.

**Summary:** We render FM1 voices offline with the msfa core from Google's music-synthesizer-for-android (Apache-2.0), vendored in `lib/fm1-core/third_party/msfa/` and compiled on first use with the system `c++` (no sudo, no Homebrew, no pip wheel). It is the same core Dexed is derived from, plays our 155-byte VCED voices as they are, and is checked in `test_emu.py` against known DX7 properties, not against a hardware recording.

**Question:** What can render DX7 voices on this Mac, scriptable from Python, with no windows and no installs that need sudo? Used by [fm1-voice-map-sources.md](fm1-voice-map-sources.md) voices and the M14 organ ([fm1-organ.md](../technical/fm1-organ.md)).

**Constraints:** Native Apple Silicon, headless, a licence we can vendor, 155-byte VCED input, several voices mixed at once.

## Choice

| Candidate | Verdict |
|---|---|
| **msfa** (https://github.com/google/music-synthesizer-for-android, commit `f67d41d`, 2017-09-12, Apache-2.0) | **Chosen.** About 20 small C++ files with no dependencies, a `Dx7Note` class that takes the 156-byte unpacked patch directly. The reference origin of the open DX7 emulations; Dexed's `Source/msfa` is this code plus fixes. |
| Dexed (https://github.com/asb2m10/dexed, GPL-3.0 plugin, its `Source/msfa` is Apache-2.0) | Not used. The plugin needs a plugin host. Its msfa fork drags in a tuning library, MTS-ESP and logging headers, and a larger `Controllers` setup, for fixes that do not touch our voices (LFO table, tuning, MPE, portamento). Revisit if a voice shows an LFO or pitch EG mismatch on the FM1. |
| FluidSynth, sample based GM | Not DX7 maths. Not tried. |
| pip packages | No maintained DX7 renderer found; none installed. |

Provenance: cloned from GitHub over HTTPS, files copied unmodified into `lib/fm1-core/third_party/msfa/` (with its `LICENSE`), except `fm1emu.cc` (ours, the C wrapper) and `build.sh`. Dropped: Android glue, NEON assembly, the MIDI `SynthUnit`, the ring buffer, the resonant filter, `main.cc`.

## How it works

- `lib/fm1-core/third_party/msfa/fm1emu.cc` gives each part 16 `Dx7Note` slots, its own LFO and the 155 voice bytes (operator switch byte set to all six on). It copies `SynthUnit`'s note allocation and output scaling, minus the filter, which is not a DX7 stage.
- `lib/fm1-core/emu.py` loads the library through `ctypes`, builds it into `lib/fm1-core/build/` (git-ignored) when the sources are newer, and mixes parts in numpy. Output is mono duplicated to two channels at the requested rate (44.1 kHz default).
- Events snap down to a 64-sample block start (1.5 ms at 44.1 kHz). That is timing jitter well below a musical grid, not a pitch effect.
- The `channel` field is accepted and ignored: every part is its own synth, so there is no V16-style shared voice pool or shared FX chain. The FM1's filter, reverb and delay are not modelled.
- No FM1 specifics: the real unit has a DAC and analog stage after the DX7 maths, and its firmware may differ in EG and LFO details.

## What the tests prove

`test_emu.py` runs in about a tenth of a second. It checks:

- Pitch: notes 33 to 93 land on equal temperament within 0.3% (A4 = 440 Hz); coarse ratio 3 gives 660 Hz at note 57.
- Output level: steps of 0.75 dB per unit (20 log of the rms ratio, over 8, 24 and 40 steps), the DX7 rule.
- Envelope: attack to the peak, decay by 19 steps of 0.75 dB to a held plateau, release to silence after key up.
- Velocity sensitivity changes level by over 6 dB.
- ROM1A **E.PIANO 1** (the packed voice shipped in msfa, unpacked to VCED in the test): fundamental on C4 = 261.6 Hz, decays under a held key, damps after release, and is brighter at high velocity.
- The M14 **DEEP ORGAN** voice, rebuilt from the `organ_edits()` parameter writes in `organ.py` via `emu.voice_from_edits`: sustained partials at 0.5, 1, 2, 3 and 4 times the played pitch.
- Mixing: two parts equal the sum of the parts rendered alone; a four-note chord shows all four pitches.

## Limits

- No reference recording of a real DX7 or FM1 was compared. Accuracy rests on the known DX7 rules above and on msfa's standing as the base of Dexed. Do not claim bit-exactness with hardware.
- msfa has no operator-switch input beyond all-on, no pitch bend, aftertouch or modwheel, no portamento. Voices that depend on the DX7's key-sync LFO details may differ slightly from newer Dexed releases.
- Needs the Xcode command line tools (`c++`) once.

## Note for agents

Voice bytes are VCED order, operator 6 first (see the voice map doc). Build a voice from FM1 parameter writes with `emu.voice_from_edits`, not by hand. Tests must not call `emu.play`.
