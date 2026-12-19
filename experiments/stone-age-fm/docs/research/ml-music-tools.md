# ML music analysis tools on Apple Silicon

Researched 2026-12-18. Status: concluded (desk research only, nothing installed or run).

**Summary:** We surveyed open-source ML tools for transcription, separation, chords and beats, tagging and embeddings. Many are CUDA-first, but the useful ones run on this Mac (arm64, no NVIDIA) on CPU or MPS. Top 3 for `tools/analyze_style.py` and the M12 StoneAge analysis: beat_this, essentia-tensorflow with its Discogs-EffNet/MAEST models, and basic-pitch.

**Question:** Which ML tools could deepen our game-music style analysis (EVE, StoneAge), and which run here? The user recalled "an ML project that runs on CUDA": the likeliest match is Polymath (confirmed by the user as the one they recalled: it wraps Demucs, basic-pitch and Crepe), then all-in-one (allin1), Demucs, MERT, LAION-CLAP, MT3/YourMT3. All of them have a CPU fallback except MT3.

**Constraints:** macOS on Apple Silicon, no CUDA. No global installs (use a venv or `uv`). Our inputs are decoded game-music WAVs, mostly ambient or sustained, often not drum-driven. Current analysis uses librosa only. Local Python is 3.15.2 plus `python3.13`; most ML packages pin lower, so expect a `uv` venv on 3.10 to 3.12.

**Assumptions:** The research use is non-commercial (so CC BY-NC weights are acceptable). Repo pages and PyPI metadata were read; claims not confirmed are marked "unverified". Last-commit dates were mostly not visible, so maintenance uses PyPI release dates.

## Findings

Mac column: MPS = PyTorch Metal, CPU = works on CPU only, TF = TensorFlow (arm64 wheels), CoreML = Apple runtime, CUDA = needs NVIDIA.

| Tool | Gives us (game music) | Licence | Maintenance | Runs on this Mac | Blockers |
|---|---|---|---|---|---|
| **basic-pitch** (Spotify) | Polyphonic notes to MIDI, pitch bends. Good for melody and pad note content | Apache-2.0 | PyPI 0.4.0, 2024-08 | CoreML on macOS (default), also TF, TFLite, ONNX | README: Mac M1 only Python 3.10; TF extra not default on 3.11+. Best on one instrument at a time |
| **MT3** (Magenta) | Multi-instrument transcription | Apache-2.0 | PyPI 0.2.1 from 2022, "not officially supported" | CUDA/TPU oriented (JAX + T5X), no Mac path found | JAX/T5X stack, Python <3.11. Skip |
| **YourMT3+** | Multi-instrument transcription, stronger than MT3 | GPL-3.0 | PyPI 0.1.4, 2025-08 | PyTorch, so CPU or MPS likely; unverified | Demo uses a free GPU; heavy model, slow on CPU. GPL |
| **Magenta Onsets and Frames** | Piano transcription | Apache-2.0 | Magenta repo archived 2026-01-06 | TF, but old TF pins | Archived and dated. Skip |
| **piano_transcription_inference** (ByteDance) | Piano-only transcription to MIDI | MIT (checkpoint licence not stated) | PyPI 0.0.6, 2025-01 | PyTorch, `cpu` or `cuda` only (no MPS flag) | Piano only; irrelevant for FM synth or ambient |
| **Demucs** (fork `adefossez/demucs`) | Stems: drums, bass, vocals, other. Lets us analyse bass line and pad separately | MIT code; weights unclear (6-source likely CC-NC) | v4.1.0 released 2026-07-11; original repo archived 2025-01; slow maintainer | PyTorch CPU; MPS reported to work but not documented, unverified | Python >=3.10. Needs `ffmpeg` for some formats. Most game music has no vocals, so gain is limited |
| **open-unmix** | 4-stem separation | MIT code; `umxl` weights CC BY-NC-SA | Last news 2024-04, PyPI 1.3.0 | PyTorch, MPS undocumented; unverified | Torchaudio I/O, no mp3. Weaker than Demucs |
| **Spleeter** | 2/4/5-stem separation | MIT | PyPI 2.4.2, 2025-04 | TF, but README flags M1 issues | Python <3.12, TF pin. Skip |
| **madmom** | Beats, downbeats, tempo, chords (DBN) | BSD code; models CC BY-NC-SA | PyPI 0.16.1 is from 2018, sdist only | CPU. Builds on Mac only from GitHub master | PyPI release breaks on Python >=3.10 / numpy >=1.20 (per beat_this README). Install from the `CPJKU/madmom` git repo |
| **essentia** (+ `essentia-tensorflow`) | DSP features (key, tempo, loudness) plus ML models: Discogs genre/style (400 and 519 labels), mood, instrument, voice, danceability, embeddings (Discogs-EffNet, MAEST, MSD-MusiCNN) | AGPL-3.0 code; MTG models CC BY-NC-SA | PyPI 2.1b6.dev1438, 2026-05 | CPU TF on arm64 | arm64 wheel seen only for cp314 (`macosx_15_0`), so check your Python or build from source. AGPL matters only if we distribute |
| **chord-extractor** | Chords via Chordino Vamp plugin | GPL-2.0 | PyPI 0.1.3, 2025-08 | Bundled plugin is Linux-only; on Mac you must install the Vamp plugin pack and set `VAMP_PATH` | Python <3.12. Fiddly; our own chroma templates in `analyze_style.py` already do this crudely |
| **BTC** (jayg996) | Chord recognition, large vocabulary | MIT | 14 commits, quiet | PyTorch; CPU should work, unverified | Research code, no package; pins old librosa. Possible but costly |
| **beat_this** (CPJKU) | Beats and downbeats, state of the art, no DBN needed | MIT (code and weights) | PyPI 1.1.0, 2026-04 | PyTorch, device default CUDA then CPU; MPS not mentioned but standard ops, so try `device="mps"` | Needs torch >=2.0. Optional `--dbn` needs madmom from git: skip it |
| **allin1** (all-in-one) | Tempo, beats, downbeats, section labels (intro, verse, chorus...), plus Demucs stems | MIT | PyPI 1.1.0, 2023-10; 38 commits | Default CUDA, falls back to CPU. No MPS | Needs `natten` (sdist only on PyPI, must compile on Mac) and `madmom` from git. Issues #11 (natten fails on macOS), #17 (no MPS), #28 (torch not found at install), #30 (natten 0.17.5 incompatible). Labels trained on pop (Harmonix), poor fit for ambient game music |
| **Omnizart** | Notes, drums, vocal, chords, beats | MIT | PyPI 0.6.3, 2026-05 | **Not supported on ARM macOS** (README, issue #38) | TF stack. Skip |
| **MERT** (m-a-p) | Self-supervised music embeddings (95M, 330M); 13 x 768 per clip for clustering and similarity | CC BY-NC 4.0 | Hugging Face model, current | PyTorch via `transformers`; CPU works, MPS likely | `trust_remote_code=True` (reads repo code: review once). 24 kHz input |
| **LAION-CLAP** | Audio-text embeddings, zero-shot tags with prompts like "ambient drone" | CC0-1.0 repo | PyPI 1.1.7, 2025-05 | CPU works. README example is CUDA only | README pins `torch==1.11+cu113`, a CUDA build; ignore and use a current torch. Numpy and transformers versions may clash. Music checkpoints are small downloads |
| **Polymath** (samim23) | Pipeline, not a model: Demucs stems, beat-quantised loops, tempo, key (Crepe), sections (sf_segmenter), MIDI (basic-pitch), searchable sample library | MIT | 117 commits, no releases, no dates seen | Python <=3.10 per README; TF + torch, CUDA picked up automatically, CPU implied; macOS not mentioned | Old pins (TF, Crepe). basic-pitch install may need git master. MIDI fixed at 120 BPM. The user's recalled project: a likely match, but it mostly wraps tools above, so use those directly |
| **musicnn** | Tagging (MSD tags) | ISC | PyPI 0.1.0, 2019 | TF 1.x era | Obsolete. Use the MSD-MusiCNN model inside essentia instead |

## Conclusion

**Top 3 for our pipeline** (moderately confident; nothing was run, so each needs a short install trial):

1. **beat_this.** Best-in-class beats and downbeats. It is MIT, light, pure PyTorch, and runs on CPU without natten or madmom. It replaces the weak `librosa` beat and tempo estimate that our chord smoothing relies on. Install it in a `uv` venv and skip `--dbn`.
2. **essentia-tensorflow with the Discogs-EffNet embeddings and style models.** One package gives style tags (519 Discogs styles, mood, instrument, voice/instrumental) and an embedding for comparing tracks and scenes. It gives the "style" signal we lack. Blockers: arm64 wheel is cp314 only, so use Python 3.14 or build from source. Models are non-commercial, code is AGPL (fine for internal analysis).
3. **basic-pitch.** Note-level MIDI from the decoded WAVs, to measure melody range, note density and pad voicing against what the FM1 engine plays. CoreML is the default on macOS. Pin Python 3.10 per its README. Weaker on dense mixes: run on Demucs "other" stem if that matters.

Runners-up: **MERT** or **LAION-CLAP** for embedding similarity between scenes if essentia's embeddings are not enough (both CPU-capable, both non-commercial or unclear licence). **Demucs** only if we want stem-wise analysis. **Not worth it here:** allin1 (natten build, pop-trained sections), Omnizart (no ARM), MT3, Onsets and Frames, Spleeter, musicnn. The project the user recalled is Polymath (separate stems, quantise to a beat grid, extract key, tempo and MIDI into a sample library). It targets recomposition rather than style statistics, and its pins (Python <=3.10, TF) are old, so borrow its recipe (Demucs + basic-pitch + beat tracking) rather than install it. allin1 and MT3 are also poor fits for this Mac.

Unknown: real speed on CPU for each; whether `device="mps"` works for beat_this, MERT and Demucs; which Python the essentia arm64 wheels cover beyond cp314; Demucs weight licences.

**Outcome:** Nothing decided. Suggested next step for M12: try the three in a throwaway `uv` venv outside the repo, one StoneAge track each, and record timings here.
