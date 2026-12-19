# Marinas village BGM source

Researched 2026-12-19. Status: concluded (original track located; two source-code and map-data caveats below).

**Summary:** The music of 玛丽娜斯渔村 (Marinas, map 2000) is the original StoneAge file `data/bgm/sabgm_t0.wav`, the same file and the same track as 萨姆吉尔村 (Shamgil, map 1000). The match against the screen recording is 0.9953 normalized correlation, the next best candidate is 0.069. Both maps call one resource through map music marker 40.

**Question:** Which original track is in the Marinas recording, and do Marinas and Shamgil share it? Needed by Marinas Lab (mission M23) to score its synthesised version against the real source.

**Constraints:** Read-only on the local reference copy of the game client (not in this repo). The audio stays local and git-ignored (copies under `scratch/marinas-lab/`, never committed). Matching uses `scratch/marinas-handoff/match.py` unchanged.

**Assumptions:**
- The reference recording (`scratch/marinas-handoff/reference/clip.wav`) was played at original speed and is a continuous excerpt, as `match.py` requires.
- The StoneAge importer's map data is faithful to the original map object markers. I did not re-derive markers from the raw server maps.

## Findings

### Evidence

| Item | Value | Where |
|---|---|---|
| Marinas | map **2000**, 玛丽娜丝渔村 (the manifest writes 丝, not 斯), kind village | `world/manifest.json` in the local reference copy, `maps."2000"` |
| Shamgil | map **1000**, 萨姆吉尔村, kind village | same manifest, `maps."1000"` |
| Music chosen for both | `world/audio/sabgm_t0.wav` | same entries, field `music` |
| Why | each map has four map object markers with tone **40** (1000: 4, 2000: 4; Jaja 3000: 5, Karutana 4000: 3) | `client/assets/legacy/world/1000.map`, `2000.map` (`music_markers`) |
| Marker to track | `MUSIC = {40: 'sabgm_t0.wav', 41: 'sabgm_t1.wav', ...}` | `tools/import_world.py:80`; picks the most common marker per map (lines 403 to 405) |
| Original playback code | `play_map_bgm(tone)`: `case 40: map_bgm_no = 4`; `bgm_tbl[4]` is `data\bgm\sabgm_t0.wav` (volume 95, loop flag 2). `case 41` maps to entry 3, `sabgm_t1.wav` | `t_music.cpp` in the reference client copy (the 8.5 client, lines about 2780 and 3253) |
| Track title | 萨姆吉尔村 | `client/assets/legacy/music/manifest.json`, `sabgm_t0`: 71.021 s (cut at the loop end), `loop_start` 2.465 s, source "map marker 40 (Samgir, Marinas, Jaja, Karutana)" |
| Interiors | the village-chief houses 1006, 2006, 3006 and 4006 also list `sabgm_t0.wav`; other interiors have no marker and keep the previous track | same manifest; `docs/content/audio.md` rule |

### Original files

| Client | Path | SHA-256 | Format |
|---|---|---|---|
| 8.0 (`SA8.0`, file dates 2011-04-07) | `.tools/legacy/Stoneage8.0-Windows.zip`: `SA8.0+-+*/data/bgm/sabgm_t0.wav` | `8815e603...ec57` | PCM 8-bit stereo 22050 Hz, 1,568,011 frames, 71.0 s |
| 2.5 (`SA2.5-20260823`) | `.tools/legacy/client25.rar`: `SA2.5-20260823/SA2.5/stoneage2.5/data/bgm/sabgm_t0.wav` | same | same |
| StoneAge imports | `client/assets/legacy/sabgm_t0.wav`, `client/assets/legacy/world/audio/sabgm_t0.wav`, `client/assets/legacy/music/sabgm_t0.ogg` (Ogg Vorbis q6 transcode, not original bytes) | WAVs same as above | WAV copies identical |

Full hash: `8815e603b3b40a8fa7cc5ef875baa31a0e5047943b9c0dd453893c13737aec57`. The 2.5 and 8.0 files are byte-identical for both `sabgm_t0.wav` and `sabgm_t1.wav` (`b30f4ed1...065f`), so the village music did not change between those clients. Local copies for the lab: `scratch/marinas-lab/bgm80/`, `scratch/marinas-lab/bgm25/`.

### Match against the recording

`python match.py ../../scratch/marinas-lab/bgm80` (26 WAVs; `sabgm_s0`, `t11`, `t12` are shorter than the 16 s query and skipped):

| Rank | Candidate | corr | clip_start |
|---|---|---|---|
| 1 | `sabgm_t0.wav` | **+0.9953** | +0.08943 s |
| 2 | `sabgm_f2.wav` | +0.0689 | |
| 3 | `sabgm_b0.wav` | +0.0661 | |
| (`sabgm_t1.wav`, the other village track) | | +0.0509 | |

The 2.5 copy gives the same numbers. A 0.995 score with an unrelated field at about 0.07 is a single clear winner. An aligned 44.1 kHz mono extract (`--extract`, 18.53 s, unmodified level) is at `scratch/marinas-lab/runs/aligned-t0.wav`. Machine-readable summary for the other workers: `scratch/marinas-lab/SOURCE.json`.

### Three separate conclusions

| Question | Answer | Basis |
|---|---|---|
| Same **track** (same piece of music)? | **Yes.** Marinas and Shamgil both play 萨姆吉尔村 / `sabgm_t0`. | Importer manifest, original `play_map_bgm` |
| Same **file**? | **Yes.** One file, `sabgm_t0.wav`, SHA-256 above; no village-specific variant exists in 2.5 or 8.0. | Hash identical across clients; no other file matches the recording |
| Both maps **call the same resource**? | **Yes**, through marker 40 (`bgm_tbl[4]`), the same call for Jaja and Karutana. | `import_world.py`, `t_music.cpp`, `world/*.map` markers |

The recording title pointed at Marinas, but the file is the shared village track; the recording would sound the same in Shamgil.

## Conclusion

Use `sabgm_t0.wav` (aligned extract above) as the scoring source for Marinas Lab. Confidence high for the identity (match score, hashes, code path agree).

**Not found or not checked:**
- The raw server map files (`gmsv/data/map/...`) were not re-read; the marker counts come from the StoneAge importer's output.
- The 8.5 client source (`t_music.cpp`) is the only playback code read; GBK comments in it are garbled, so the marker names are inferred from code, not from comments. No 8.5 binary data was checked.
- `map/bgm0.dat` to `bgm2.dat` in the 8.0 client are two-byte "last marker" caches written by `play_map_bgm`, not a map-to-track table.
- Versions before 2.5 and the 1999 Japanese release were not available.
- No loudness or speed comparison beyond `match.py` was done; the recording's level was not matched to the file.

**Outcome:** `docs/research/marinas-bgm-source.md` is the shared reference for M23; no decision needed.
