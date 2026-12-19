# Layer rounds 5 to 7 (anchor plus one FM layer)

Summary: from round 3 every candidate is the anchor c06 (Mix7 without Air) plus only the Air-role FM layer. `candidates/search_other.py` searches the layer parameters against the Demucs `other` stem; `candidates/build_rounds.py` builds three review rounds (numbered 5 to 7: round 3 is `build_round3.py`, round 4 `build_round4.py`) from the result. The anchor is a reference_only control (sample-based); the layer is synthesised. Scores are distances, never "% restored".

## Search

```sh
nohup uv run python -m candidates.search_other --minutes 12 --notes v7 > scratch/search_other/v7.log 2>&1 &
nohup uv run python -m candidates.search_other --minutes 12 --notes PATH/air_transcribed.json > scratch/search_other/tr.log 2>&1 &
```

Same space as `candidates/search.py` (organ-darker, 6 carriers, envelope, note length, octave layer, layer gain). The rendered layer alone, RMS-matched to the stem, is compared to `other.wav` of the original window (band spectra at four sizes, onset correlation, chroma). Results cache in `scratch/search_other/<tag>.jsonl` keyed by parameter hash; reruns resume. `--notes` takes `v7` (Mix7 Air MIDI) or a worker-A JSON (`start_s, dur_s, midi, vel`). The stem holds Dry and bleed too, so the objective is a ranking aid only.

## Rounds

`uv run python -m candidates.build_rounds [--rounds 5 6 7] [--transcribed PATH]`, output `scratch/rounds/roundN/candidates/` (review page layout, plus `params.json`).

- Round 5: anchor and 8 farthest-first picks of the search, V7 notes.
- Round 6: anchor and 4 of those parameter sets, each as a V7 version and a transcribed-notes version.
- Round 7: anchor and 4 existing voice families (pad, lead, organ-reedier, deep-organ), V7 and transcribed.

Spread rule: drop a pick whose layer alone correlates above 0.85 with an accepted one, and any clip whose full mix correlates above 0.98 with another (the shared anchor makes full-mix correlation alone far too lenient). Equal RMS over the window, one common gain. Transcribed notes: `--transcribed`, else `scratch/notes/air_transcribed.json`, else the basic-pitch `other` MIDI (fallback, noted in the candidate text).

## Phone review

Serve a round with the page, then expose it with `ts-serve PORT` (a fish function: `tailscale serve --bg --https=PORT PORT`; `ts-serve PORT off` stops it). The page has large touch targets, starts audio on a tap, plays a silent HTML audio element so iOS does not mute Web Audio with the ringer switch off, and resumes the context when the tab returns.
