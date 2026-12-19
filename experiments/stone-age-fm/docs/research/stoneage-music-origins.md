# StoneAge music origins

Researched 2026-12-18. Status: concluded (composer not found).

**Summary:** We looked for who composed the music of StoneAge (石器时代) and how. No public source names a composer or sound team. The only hard evidence is a private reference copy of the game client (`projects-stone-age`, not part of this repo): the shipped BGM are 28 stereo WAV files streamed through DirectSound, and the engine also carries an unused-in-shipping MML sequencer with wave-sample tones.

**Question:** how was StoneAge's "primitive" music made (composer, format, hardware, style choices), so the FM1 engine can imitate it faithfully?

**Constraints:** read-only web research, no audio downloads. Searches were run through a general web search tool and page fetches. Baidu Baike, Bahamut, Bilibili, NicoNico and archive.org were not usable through it (Baike returned only a title shell, namu.wiki returned 403).

**Assumptions:** that the BGM in the 8.5 client source match the originals closely enough to say something about the 1999 release (the source is a later Chinese-server client).

## Findings

| Claim | Source | Confidence |
|---|---|---|
| Developer and IP owner is 日本システムサプライ (Japan System Supply, JSS), not "Digital Adventure". First made 1999. Later rights passed to DigiPark. | [ja.wikipedia ストーンエイジ (ゲーム)](https://ja.wikipedia.org/wiki/%E3%82%B9%E3%83%88%E3%83%BC%E3%83%B3%E3%82%A8%E3%82%A4%E3%82%B8_(%E3%82%B2%E3%83%BC%E3%83%A0)), [zh.wikipedia 石器時代 (遊戲)](https://zh.wikipedia.org/wiki/%E7%9F%B3%E5%99%A8%E6%97%B6%E4%BB%A3_(%E6%B8%B8%E6%88%8F)) | High |
| Service eras: Japan JSS 1999-10-15 to 2001-03-31, DigiPark 2003-12-16 to 2010-02-24; Taiwan Huayi from 2000-04; Mainland China from 2001-01-12; Korea Enium from 2000-12-11. | zh.wikipedia page above | High (as quoted by Wikipedia) |
| JSS also made Cross Gate; its staff moved to Dwango after JSS collapsed. A game master nicknamed 零号機 was prominent. No sound staff named. | [ja.wikipedia 日本システムサプライ](https://ja.wikipedia.org/wiki/%E6%97%A5%E6%9C%AC%E3%82%B7%E3%82%B9%E3%83%86%E3%83%A0%E3%82%B5%E3%83%97%E3%83%A9%E3%82%A4) | High |
| Composer and sound team of StoneAge: **not found** in ja/zh Wikipedia, JSS article, or web searches in Japanese, Chinese and English. | the pages above plus about eight searches | High that it is not on those pages; unknown elsewhere |
| Cross Gate (the sibling JSS game) lists its composer as 非公表 (undisclosed) for the base game and PUK1, with 伊藤賢治 only on PUK2/PUK3 (a different developer era). By analogy StoneAge credits were probably also never published. | [atwiki ゲーム音楽ベスト100 クロスゲート](https://w.atwiki.jp/gamemusicbest100/pages/1837.html) | Medium for Cross Gate, low as an inference for StoneAge |
| No official soundtrack release or VGMdb entry for StoneAge was found. | VGMdb and general searches returned only unrelated "Stone Age" works | Medium (VGMdb not searched directly) |
| Fan material is limited to loop uploads (e.g. 加加村 and 玛丽娜斯村 hour-long loops on YouTube) with no composition commentary. | [YouTube 加加村](https://www.youtube.com/watch?v=orV2Chvc-PY), [YouTube 玛丽娜斯村](https://www.youtube.com/watch?v=USyrNrFA-Vo) | Medium |
| No interviews, academic papers or arrangements discussing the composition were found. | searches | Medium |

### Original format (from the local source, `projects-stone-age/references/anson1788-stoneage/.../系统/t_music.cpp`)

| Claim | Evidence | Confidence |
|---|---|---|
| BGM are plain WAV files at `data\bgm\sabgm_*.wav` (28 references, ids like `sabgm_t0` town, `f0` field, `b0` battle, `d2` dungeon, `s0` jingle). | `bgm_tbl[]` at about line 2780 | High |
| BGM play as a DirectSound stream (`pDSData_stream`, `DirectSoundNotify`, `dwSoundInit2`), looped by a per-track flag (`BGM_AUTO_LOOP`), with per-track volume and a fade. A `cdda_play` path also exists for CD audio. | `t_music.cpp` lines about 2629-2750, 3491-3625 | High |
| SFX are mono WAVs listed in `sndconfig[]` (`data\se\sap_*`, `sae_*`, `sam_*`), loaded into DirectSound buffers, with 11025/22050/44100 Hz handled. | `systeminc/sndcnf.h`, `t_music.cpp` about line 535 | High |
| The engine also contains a **MML sequencer** (`music_read` reads `oft.mml`; commands for tempo, tone number, detune, LFO, pedal, chord "waon", repeat) that plays **sampled WAV tones** (`TONE_MAX` 500) as instruments. This suggests the music was originally authored as MML with a sample-based soft synth, not General MIDI. Whether the shipped BGM were rendered from it is **unconfirmed**; the shipped client loads `sabgm_*.wav` instead. | `t_music.cpp` defines at lines 721-738, `music_read` at line 1082 | Medium for the mechanism, low for it being how the BGM were made |
| Hardware or sound source used by the composer: **unknown**. | no source | n/a |
| Our analysis: the tracks are 22.05 kHz mixes (brightness above 11 kHz unavailable). | [stoneage-style-profile.md](stoneage-style-profile.md) | High |

### Composition traits

No source describes them. The only evidence is our own audio analysis in [stoneage-style-profile.md](stoneage-style-profile.md) and [game-music-survey.md](game-music-survey.md) (26 mixes): town about 113 BPM and bright with a bouncing low part, battle about 145 BPM with dense attacks, dungeon about 105 BPM with a drone and isolated bells, and an overall "mallets, reeds, short brass accents" impression. Those are our readings (confidence per that doc: BPM medium, key and chords low), not statements by the creators.

## Conclusion

Composer and sound team: not publicly documented as far as these searches reach. Original format: 16-bit-era WAV streamed via DirectSound, with an in-engine MML plus sample-tone sequencer present in the code. Style claims such as scales or "tribal" choices have no written source, so derive them from the audio.

**Still unknown and worth a human check:** Baidu Baike, Bahamut and Bilibili comment threads, NicoNico, 5ch threads, archive.org copies of the 1999 official site (stoneage.jp era) and the Gamebase/Wangchao retrospectives linked from the zh.wikipedia page ("网游十年：《石器时代》", "线上游戏的石器时代 gamebase"). These were not readable with the tools available here. The unchecked game-credit screens inside the Japanese client (ending or about box) might name the sound staff.

**Outcome:** nothing yet; use the audio analysis rather than citations when describing StoneAge style.
