# Research docs

Records of research: anything we looked into, what we found and what came of it. One topic per file, named after the topic (`screen-capture-apis.md`); add a line here for each. Each file:

```markdown
# <Topic>

Researched <YYYY-MM-DD>. Status: <open, concluded or stale>.

**Summary:** one to three sentences: the question, the answer and what came of it.

**Question:** what we wanted to know, and why it mattered.

**Constraints:** limits the answer had to fit: platform, licence, budget, performance, existing code.

**Assumptions:** what we took as true without checking. If one turns out wrong, revisit the conclusion.

**Findings:** what we found, with the evidence: links, commands run, numbers, quotes.

**Conclusion:** the answer, how sure we are, which assumptions held, and what is still unknown.

**Outcome:** what came of it: a decision (link its file in docs/decisions/), an idea in docs/product/ideas.md, or nothing yet.
```

When a constraint or assumption changes, mark the record `stale` and update the summary.
- [fm1-firmware-backup.md](fm1-firmware-backup.md): ways to back up FM1 stock firmware and user data before SysEx experiments (soft key + flash dump recommended).
- [fm1-midi-protocol.md](fm1-midi-protocol.md): stock FM1 live-control SysEx/CC format, address map, never-send blacklist, BLE limits and ordered safe experiments.
- [fm1-unbricker-audit.md](fm1-unbricker-audit.md): source audit of MvaveFM1Unbricker at a pinned commit (read-only paths, runbook, verdict: safe with changes).
- [fm1-live-edit-experiments.md](fm1-live-edit-experiments.md): first hardware tests of live param edits over BLE (transpose and algorithm work, held notes do not change, `pc` restores, OP1 level had no effect).
- [fm1-engine-knobs.md](fm1-engine-knobs.md): live knobs for the generative engine (filter, reverb, delay CCs work; delay real-time; `pc` resets FX; operator level writes work, feedback inaudible).
- [game-music-survey.md](game-music-survey.md): where EVE Online (Wwise banks, vgmstream needed) and StoneAge (26 Ogg tracks) music lives, representative tracks, tooling and a style-profile pipeline.
- [stoneage-style-profile.md](stoneage-style-profile.md): six scene profiles across 26 mixes and two individual loops, note statistics and confidence limits.
- [eve-style-profile.md](eve-style-profile.md) covers ten EVE mixes, sustained harmonics in five favourites and FM1 settings.
- [ml-music-tools.md](ml-music-tools.md): survey of ML music analysis tools on Apple Silicon (transcription, separation, beats, tagging); top 3: beat_this, essentia-tensorflow models, basic-pitch.
- [fm1-voice-map-sources.md](fm1-voice-map-sources.md): verified FM1 edit-buffer layout from community editors (op 6 first, algorithm 134 zero-based, no op mask or checksum), whole-voice write by 155 param writes, envelope override caveat.
- [stoneage-music-origins.md](stoneage-music-origins.md): who composed StoneAge music and in what format; no composer found online, WAV streamed via DirectSound, engine also has an MML sample-tone sequencer.
- [fm1-multitimbral.md](fm1-multitimbral.md): V15 is single-timbre with 12 voices, V16 adds eight parts on separate channels with 20 shared voices and one shared FX chain; realistic simultaneous instruments and five minimal hardware checks.
- [fm1-custom-firmware.md](fm1-custom-firmware.md): community firmware survey; DX747 gives eight channel-addressed DX7 parts with per-channel SysEx voice upload and CC7 level (unverified on hardware); recovery, brick risk and why a from-scratch firmware is not worth it.
- [audio-llm-transcription.md](audio-llm-transcription.md): can audio LLMs (GPT-6.3 Astra, Gemini, Qwen-Omni) turn music into a score? No, text only and F1 under 50%; MuScriptor (open, MIDI and MusicXML, Metal) is the recommended route, untested pending a Hugging Face login.
- [mac-emulator-engines.md](mac-emulator-engines.md): offline DX7 renderer on the Mac (msfa core, Apache-2.0, vendored and built with `c++`), why not Dexed, what `test_emu.py` proves and its limits.
- [stoneage-instruments.md](stoneage-instruments.md): per-track StoneAge instrument tags (Demucs stems, Discogs-EffNet) and FM1 voice recipe hints, install steps and failures.
- [Polymath evaluation](polymath-evaluation.md): installed and run on sabgm_t1; needs ~6 fixes on arm64, adds little over beat_this + Demucs + essentia, verdict skip.
- [symbolic-music-model.md](symbolic-music-model.md): Anticipatory Music Transformer prompted with Basic Pitch transcriptions of StoneAge t1 and b0; two of four continuations usable, no copying found, speed on this Mac.
- [marinas-f-reproduction.md](marinas-f-reproduction.md): Marinas Lab F baseline reproduces (render byte-identical in 5 s, verify passes; refit loss matches, gains drift slightly).
- [marinas-bgm-source.md](marinas-bgm-source.md): Marinas (map 2000) and Shamgil (map 1000) both play `sabgm_t0.wav` via map marker 40; same file in 2.5 and 8.0 clients, match 0.9953 against the recording.
- [m23-1-percussion-plan.md](m23-1-percussion-plan.md): M23-1 plan to re-study the opening percussion of `sabgm_t0`, resynthesize it and judge it by blind listening.
- [m24-layered-hit-plan.md](m24-layered-hit-plan.md): M24 plan to decompose the opening hit into layers, synthesize and stack them, and run blind round 4.
- [fm1-dsp-port-feasibility.md](fm1-dsp-port-feasibility.md): what is known and unverified about porting the Marinas synth to FM1 firmware (chip, RAM, flash, 128-frame block, toolchain); plan is to read the SDK, then time one fixed-point voice.
- [stoneage-composition-analysis.md](stoneage-composition-analysis.md): musical reading of the StoneAge town and battle loops (mode, harmonic rhythm, bass cells, motifs, form, layer roles) and the abstract rules behind `profiles/stoneage-grammar.json`; other tracks low confidence.
- [audio-to-midi-tools.md](audio-to-midi-tools.md): bake-off of free audio-to-MIDI tools on StoneAge scenes; Basic Pitch per Demucs stem wins, YourMT3 untested.
- [m23-1-source-analysis.md](m23-1-source-analysis.md): what the first 9 s of `sabgm_t0` contain: a fixed PCM-like percussive hit at constant speed plus a separate 62/86 Hz bass tone, clean-hit files, cross-track search.
- [m23-1-g-vs-latest.md](m23-1-g-vs-latest.md): M23-1 audit of why G beat the "latest" Marinas render: latest is a class-preset ensemble, 3.9 LU quieter with a different mix chain; the score weights noise bands about 15x more than bass, drums and pluck.
- [m23-1-synth-models.md](m23-1-synth-models.md): five parametric models (modal, additive, FM, noise plus resonators, hybrid) fitted to the first hit of `sabgm_t0`, four versions each; multi-metric scores, held for blind listening.
- [m24-layered-hit.md](m24-layered-hit.md): decomposition of the `sabgm_t0` opening hit into click, noise, body and a separate bass tone; per-hit accent (not a pair rule); JSON layer synth and four renders of the opening.
