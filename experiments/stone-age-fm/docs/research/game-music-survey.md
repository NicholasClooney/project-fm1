# Game music survey: EVE Online and StoneAge

**Summary.** Both games' music is on this machine and readable without touching either install. StoneAge is the easy one: 26 Ogg Vorbis tracks (plus a manifest with title, kind and loop points) in the sibling project, decodable with ffmpeg today. EVE is harder: music is Wwise interactive music (segments and stems inside `.bnk` banks, plus some long streamed `.wem` files), the `.wem` codec is Wwise Vorbis that ffmpeg cannot decode, so we need `vgmstream-cli` (not installed; `brew install vgmstream`). Neither source has MIDI, so pitch statistics must come from audio (librosa, basic-pitch). Extract statistics only; never commit audio or transcriptions. Surveyed read-only on 2026-12-18.

## EVE Online

- Install: `/Applications/eve-online.app` (639 MB launcher, Electron). The game lives in `~/Library/Application Support/EVE Online/SharedCache/` (about 18 GB).
- Layout: `SharedCache/index_tranquility.txt` lists the app files; `SharedCache/tq/EVE.app/Contents/Resources/build/resfileindex.txt` (122,859 lines) is the resource index. Each line is `res:/path,<folder>/<hash>,<md5>,<size>,<compressed size>`; the file is `SharedCache/ResFiles/<folder>/<hash>`. Only part of the game is downloaded: of 3,187 audio entries, 1,341 are present locally.
- Audio entries: `res:/audio/essential_media/` (1,281), `res:/audio/media/` (1,898), per-language `voice.bnk`. No `.ogg`/`.mp3`. Total audio about 3.3 GB in the index.
- Music banks (both present locally, standard Wwise `BKHD` format):
  - `res:/audio/essential_media/music.bnk` (38 MB): 567 embedded wems, HIRC with 954 music tracks, 507 music segments, 21 playlists.
  - `res:/audio/essential_media/music_essential.bnk` (12 MB): 1,305 embedded wems, 1,530 music tracks, 819 segments, 33 playlists.
  - `res:/staticdata/musictriggers.fsdbinary` (29 KB): maps game events to music triggers.
- Long streamed wems that the banks reference as sources (these are the full-length tracks; wem names are numeric Wwise IDs, not titles):
  - `essential_media/809104287.wem` 1411.7 s (23.5 min), `essential_media/472742870.wem` 595.8 s
  - `essential_media/920838326.wem` 352.7 s, `essential_media/834748669.wem` 331.0 s, `essential_media/61869357.wem` 230.8 s
  - `media/228454503.wem` 341.0 s, `media/105010694.wem` 324.5 s, `media/378562484.wem` 345.6 s, `media/162625935.wem` 338.2 s, `media/139921966.wem` 300.9 s
  - Mapping verified only as "ID appears in the music bank" (music.bnk for the `media/` ones, music_essential.bnk for the `essential_media/` ones). Which are ambient or space themes is unconfirmed; listen or read the HIRC graph (music track to segment to playlist) to label them.
  - About 430 wems exceed 1 MB; most of the larger `media/` ones are not downloaded locally.
- Format: RIFF/WAVE with codec tag `0xFFFF` (Wwise Vorbis), 48 kHz stereo, about 106 kbps. `ffprobe` reads the container and duration, but ffmpeg cannot decode it ("Unsupported codec"). `vgmstream-cli` decodes it.
- Free style data without audio: the HIRC music segments carry tempo and time signature, and playlists show section structure and transitions. Parse with a small Python reader (done as a proof: section sizes and node counts above) or `bnkextr`/`wwiser`.
- Extractable without modifying the install: yes. Everything is plain read-only files; decode from a copy.

## StoneAge

- Project: `~/Source/Projects/projects-stone-age` (only match for *stone-age*). Other asset dirs there hold SFX (`battle/audio` 50, `riding/audio` 15, `world/audio` 5, `mvp/audio` 3), not music.
- Music: `client/assets/legacy/music/` has 26 `sabgm_*.ogg` files (Ogg Vorbis, 22,050 Hz stereo) and `manifest.json` (id, title, kind, seconds, loop_start, source). The files were converted from the original client's WAV with `smpl` loop points; this is already a derivative, so low sample rate caps brightness analysis near 11 kHz. No MIDI anywhere.
- Kinds: town (t0-t7, 8 tracks incl. Samgir village, elemental cities, casino), field (f0-f2, t9), dungeon (d0-d2, t8), battle (b0-b4, t10), theme (s1 login), jingle (s0 victory, t11, t12).
- The StoneAge project's AGENTS.md says never commit imported original assets, so keep copies out of Git here too.

## Representative tracks

| Game | Track | Path | Duration |
|---|---|---|---|
| EVE | long ambient candidate | `.../ResFiles/05/056484d02460dfe7_11d9c8b4ac2328f52b5b68b9f00ad639` (`809104287.wem`) | 1411.7 s |
| EVE | mid-length candidate | `.../ResFiles/e6/e6990cb80a404c41_66af169f01f55eee5e147f4caf09653d` (`472742870.wem`) | 595.8 s |
| EVE | shorter track | `essential_media/920838326.wem` (352.7 s) or `media/228454503.wem` (341.0 s); look up the hash in `resfileindex.txt` | about 340-350 s |
| StoneAge | town: Samgir village | `~/Source/Projects/projects-stone-age/client/assets/legacy/music/sabgm_t0.ogg` | 71.0 s (loop from 2.47 s) |
| StoneAge | field: overworld | `.../music/sabgm_f0.ogg` | 113.6 s (loop from 27.2 s) |
| StoneAge | battle: ordinary | `.../music/sabgm_b0.ogg` | 48.0 s |
| StoneAge | dungeon: underground passage | `.../music/sabgm_d2.ogg` | 85.3 s (loop from 21.3 s) |

`...` = `~/Library/Application Support/EVE Online/SharedCache`. Listen before treating any EVE file as "space ambient": the three candidates above are only known to be music-bank sources.

## Tooling on this machine

- Installed: `ffmpeg`/`ffprobe` (`/opt/homebrew/bin`), `uv` (mise), `python3` (Homebrew). `pip` has no numpy/librosa/mido.
- Missing: `vgmstream-cli` (`brew install vgmstream`, stable r2168 available), `fluidsynth` (not needed).

## Proposed pipeline

1. Scratch dir `scratch/game-music/` in project-fm1, gitignored (add `scratch/` to `.gitignore`).
2. Copy the chosen tracks in (`cp`; never write into the game dirs). StoneAge: `ffmpeg -i x.ogg -ac 1 x.wav`. EVE: `vgmstream-cli -o x.wav <copy>.wem`. Pass `-I` to Python for untrusted files.
3. `uv run --with librosa --with numpy --with soundfile python tools/style_profile.py <wav>...` (script kept in the repo, outputs not audio):
   - tempo and beat grid (`beat_track`), onset density per second
   - key and mode from a Krumhansl key-profile match over chroma; scale usage histogram (pitch classes)
   - chords: chroma per beat matched to major/minor/sus templates, then a transition matrix and chord vocabulary
   - spectral centroid and RMS curves, downsampled to about 1 value per 2 s (brightness and dynamics shape)
   - section structure: self-similarity on chroma and MFCC, segment boundaries and lengths
4. Optional `--with basic-pitch` for note-level register, interval and duration histograms (works on polyphonic audio, noisy on pads; note it needs the TensorFlow or ONNX backend, which is large).
5. EVE extra: parse the bank HIRC for tempo, time signature and playlist structure, which gives cleaner structure data than audio analysis for interactive music.
6. Output `profiles/<game>.json` with aggregate statistics only (distributions, matrices, curves). No audio, no note sequences of whole pieces. Only the JSON is committed.

## Risks

- EVE tracks are interactive stems, so a full wem may be one layer rather than the mix.
- Chord and key estimation on ambient pads is fuzzy; treat it as a distribution, not a transcription.
- StoneAge sources are 22 kHz Vorbis re-encodes: fine for harmony and rhythm, weak for brightness.
