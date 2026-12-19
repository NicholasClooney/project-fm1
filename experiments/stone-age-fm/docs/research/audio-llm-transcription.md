# Audio LLMs for music transcription

Researched 2026-12-18. Status: concluded for the survey; the model tests were not run (no keys or accounts).

**Summary:** General audio LLMs (GPT-6.3 Astra, Gemini, Qwen-Omni) hear music and can describe it, but they cannot give a reliable note-level score: the best published melody F1 is under 50%, and no API gives MIDI or MusicXML. Claude has no audio input. A dedicated transcriber is the right tool. The recommended route is MuScriptor (open weights, multi-instrument, MIDI plus MusicXML, runs on Apple Silicon), with an LLM only as an optional instrument-naming helper. MuScriptor needs a free Hugging Face account to accept its licence, so we have not run it. Ask main before creating one.

**Question:** Can audio-capable AI models turn a recording (StoneAge `sabgm_t1`) into a score and an instrument list for us?

**Constraints:** Apple Silicon Mac, no CUDA. No sign-ups or payments without asking. Test clips of 30 s or less. Never commit audio or transcriptions.

**Assumptions:** Web sources are mostly secondary coverage and arXiv papers. Nothing was checked against vendor docs. Benchmarks use other music, not game FM music. The research use is non-commercial.

## Findings

| Model | Music audio in? | Note-level output? | Instruments? | Cost / where | Licence |
|---|---|---|---|---|---|
| **GPT-6.3 Astra** (`gpt-6.3-astra`, released 2026-12-11) | Yes, native audio tokens (Responses API, ChatGPT, Codex). Reports describe speech, tone and background sound; music is not mentioned | No MIDI or MusicXML feature. Only free text, so any notes would be written by the model | Can name instruments in prose, accuracy unmeasured | API only. $8 / $40 per 1M input / output tokens, audio rate not stated | Proprietary |
| **Gemini 3 / 3.1 / 3.5** | Yes, 25 tokens per second of audio | Text only. PitchBench melody F1: 3.1 Pro 14 to 16%, 3 Flash 31 to 32%. ONOTE audio to symbols: 3.1 Flash pitch 62%, duration 58% | Prose only | API only. About $1 to $1.5 per 1M audio input tokens, so roughly $0.04 per minute | Proprietary |
| **Qwen3-Omni-30B-A3B** (open) and Qwen 3.5 Omni Plus/Flash (API) | Yes | Text only. PitchBench melody F1: Plus 35 to 46%, Flash 29 to 31% | Prose only | Open model is 30B (A3B). I found no MLX build. vLLM-Omni has an MPS path. Plus/Flash are API | Qwen3-Omni Apache-2.0; Plus/Flash proprietary (weights not found) |
| **Claude (Anthropic)** | No. Messages API takes text, images and documents | None | None | n/a | Proprietary |
| **Audio Flamingo Next** | Yes | Text only, melody F1 26 to 27% | Prose | Open research model, not checked | Not checked |
| **MuScriptor** (Kyutai + Mirelo, 2026-07; small 103M, medium 307M, large 1.4B) | Yes, music mixes | Yes: MIDI, JSON events, MusicXML and per-instrument PDF (needs MuseScore 4). Detects tempo, bars | Yes: per-instrument tracks, and you can condition on chosen instruments | Local. `uvx muscriptor transcribe x.wav`, Metal/MPS automatic on Apple Silicon. Also `muscriptor.cpp` (ggml, Metal). Hosted demo at muscriptor.kyutai.org | Code MIT; weights CC BY-NC 4.0, gated on Hugging Face (login and licence accept) |
| **YourMT3+** | Yes | MIDI, multi-instrument | Yes, GM-style groups | PyTorch, likely CPU or MPS (unverified). Heavy | GPL-3.0 |
| **MT3** | Yes | MIDI | Yes | JAX/T5X, no Mac path | Apache-2.0 |
| **Basic Pitch** | Yes | MIDI, no instrument labels | No | Local, already used (`tools/analyze_stoneage.py`) | Apache-2.0 |
| **AnthemScore** | Yes | MIDI, MusicXML, PDF | No | Desktop app, paid; free tier limited to 30 s clips (prices not verified) | Proprietary |
| **MuQ / MERT** | Yes | None: embeddings only (tags, similarity) | Indirectly via tagging | Local | MERT CC BY-NC; MuQ not checked |

GPT-6.3 Astra exists. Sources: [VentureBeat](https://venturebeat.com/technology/openai-launches-gpt-6-3-astra-with-native-audio-video-perception-and-24-hour-persistent-mode), [DataCamp](https://www.datacamp.com/blog/gpt-6-3-astra). The coverage describes its audio as speech and video perception. I found no evaluation of it on music transcription, and PitchBench did not test any GPT model.

Other sources: [PitchBench](https://arxiv.org/abs/2605.26176) (melody F1: Qwen-3.5 Omni Plus 35.5 and 46.4, Gemini 3.1 Pro 16.4 and 14.2, Basic Pitch 58.8 and 27.3 on synthetic mixtures and Bach chorales; every ALM under 50%), [ONOTE](https://arxiv.org/abs/2604.20719), [MuScriptor paper](https://arxiv.org/abs/2607.08168), [MuScriptor repo](https://github.com/muscriptor/muscriptor), [muscriptor.cpp](https://github.com/audiohacking/muscriptor.cpp), [Kyutai post](https://kyutai.org/blog/2026-07-10-muscriptor/). MuScriptor's claim of beating YourMT3+ is self-reported.

## Test results

**What was available:** no OpenAI, Gemini, Anthropic or Qwen API keys in the environment; no Hugging Face token (MuScriptor weights return 401 without it); the only local model is `gpt-oss-20b` (text only). So no LLM or MuScriptor test was run. Nothing was signed up for or paid.

**What was run:** Basic Pitch (ONNX, in a throwaway `uv` venv under gitignored `scratch/m20`) on the first 30 s of `sabgm_t1` (mono, 22.05 kHz; the full track is 67 s). Result: 62 notes, MIDI range 38 to 81, no note of 1 s or longer, 5 to 19 notes per 5 s. The most common pitch classes are G (16), E (14), F# (12) and D (12), so the clip leans toward a G major or E minor area. Most low notes are repeated F# (42), consistent with a pulsing bass or percussion line. Basic Pitch gives no instrument labels and tends to fragment sustained FM tones into short notes. I did not check it by ear. No audio or transcriptions were committed.

## Conclusion

- **Does not work:** asking a general audio LLM for a score. Outputs are text, melody F1 is below 50%, and note timing is weak. Basic Pitch beats them on mixed polyphony. Claude cannot take audio at all.
- **Works (on paper):** MuScriptor gives MIDI, MusicXML and per-instrument parts locally on Apple Silicon. Confidence moderate: not run, and trained on real instruments, so FM game music may be mislabelled.
- **Route:** (1) with main's OK, create a free Hugging Face account, accept the CC BY-NC licence (fine for non-commercial research) and run `uvx muscriptor transcribe` on the 30 s clip with the `small` and `medium` models; compare against the Basic Pitch notes. (2) Keep Basic Pitch for bulk statistics. (3) Use an LLM, if at all, only to name instruments from audio and cross-check MuScriptor's labels. Gemini 3 Flash is the cheap option (about $0.02 for 30 s) but needs a key.
- **Unknown:** MuScriptor speed and quality on this Mac and on FM tones; whether Astra does better than Gemini on notes; AnthemScore prices.

**Outcome:** Nothing decided. Waiting on main: permission to create a Hugging Face account, or to use a Gemini key.
