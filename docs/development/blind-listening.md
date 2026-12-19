# Blind listening page

A local page for judging M23-1 percussion candidates by ear without knowing which is which. It lives in `tools/m23_1/blind/` and needs only Python (numpy, scipy) and a browser. Audio and results stay git-ignored under `scratch/m23-1-out/`.

## Run

```sh
# placeholder audio from the G baseline (4 variants of one 8 s segment), once
scratch/marinas-lab/venv/bin/python -m tools.m23_1.blind.make_placeholder
# serve a manifest; open the printed URL
scratch/marinas-lab/venv/bin/python -m tools.m23_1.blind.server --manifest scratch/m23-1-out/blind-placeholder/manifest.json
```

`--new` starts a fresh session (new shuffle) instead of resuming the newest `results-*.json`; `--seed N` fixes the shuffle.

## Manifest

```json
{"reference": {"file": "reference.wav"},
 "candidates": [{"id": "d-modal-1", "file": "d-modal-1.wav"}],
 "loop": {"start": 0.0, "end": 2.0}}
```

Files are relative to the manifest. 1 to 8 candidates. `gain_db` on the reference or a candidate overrides the computed loudness gain. Use wav files (`loudness.py` reads wav only).

## What it does

- The original reference is always one key away (`R`). Candidates show as A, B, C... in a per-session shuffle; ids and file names never reach the page (audio is served as `/audio/A`).
- Every source plays in sync and switching only opens another gain, so switching is gapless and keeps the position.
- Loop a short segment (`L`, `[` and `]` set the ends from the playhead, or type seconds).
- Loudness matching: `loudness.py` computes an ungated K-weighted loudness (BS.1770 filters, so LUFS-ish) per file and the server sends the gain that brings each to -23. The reference is matched too.
- Per-candidate 1-5 rating, a unique ranking (best first) and notes. Each change autosaves to `results-<session>.json` next to the manifest, with the slot to candidate id mapping, so results can be unblinded afterwards. "Save as complete" sets `complete`.

## Notes

- Loudness matching is by level only. Candidates with very different spectra or transients can still feel louder; say so in notes rather than adjusting by hand.
- Tests (`python -m unittest tools.m23_1.blind.test_blind`) run the server in-process with synthetic wavs; no browser opens. The page script is only syntax-checked (`node --check`), so open it once by hand after changing `app.js`.

## Test 1 (original vs G vs latest)

`python -m tools.m23_1.blind.make_test1` builds `scratch/m23-1-out/blind-1/` (run it from the repo root or a worktree): every file is cut 30 ms before the first flute note (9.73 s, from the Marinas score), 10 ms fade-out, G and latest are shifted earlier by their onset-envelope lag against the original (whole samples), then all three get the same K-weighted loudness. Latest goes through the same single soft clip as G (audit stage G), not the shipped separately clipped mix. `build-report.json` holds the lags, LUFS and crest numbers. The manifest `loops` list adds one-click loop buttons; `server.py --host 0.0.0.0` serves the page to a phone on the LAN.

## Test 2 (original first hit vs G vs three synth renders)

`python -m tools.m23_1.blind.make_test2` builds `scratch/m23-1-out/blind-2/`: one reference and four candidates (G plus three of D's synth renders), each a 0.13 s hit followed by 0.5 s of silence so the page loops it (loop 0 to 0.63 s, a second preset 0 to 0.3 s). All files are 22.05 kHz mono with the same 10 ms fade at the cut and the same K-weighted loudness.

- D's renders are single first hits, while G is a 9.7 s opening. So the anchor is G's own hit, not the opening: G is aligned to the recording clip (onset-envelope lag), then cut at the first clip position where the first-hit percussive sound matches (1.751 s, ncc 0.89 above 300 Hz). The recording clip starts 0.089 s into the track, so that is a replay of the first hit, not the first hit itself: G's cut contains whatever bass and decay surround that replay.
- The reference is D's extracted first hit of the track (`reference_extracted.wav`), the exact target the synths were fitted to.
- The three synths are picked by measured quality and diversity (model and version), never by listening; the reasons are in `build-report.json`. Three of D's renders have inverted polarity against the reference (waveform correlation about -0.87); that is inaudible on a single hit and left as D rendered it.
- The page is the phone and dark version from branch `m23-2-mobile-dark` (`5f998e6`), served from the `m23-2-part` worktree (not this repo's `server.py`): `server.py --manifest scratch/m23-1-out/blind-2/manifest.json --port 8231 --host 0.0.0.0`.

## Test 2 result

The user said "A is the most like it", without scores (the page saved no ratings, so the results file is incomplete). Mapping: A = d-16 (hybrid-balanced), B = d-06 (additive-thump), C = G's own hit, D = d-17 (noise_res-airy). The ear agrees with the lowest spectral error (hybrid-balanced); G's own hit was not picked.

## Test 3 (original vs G vs G with the hybrid-balanced click)

`make_test3.py` builds `scratch/m23-1-out/blind-3/` (`python -m tools.m23_1.blind.make_test3` with the marinas venv, from the repo root or a worktree). Reference: the original clip, cut at 9.70 s with a 10 ms fade as in test 1. Candidates: G and G with the hybrid click, nothing else. Both are aligned by one lag (G's onset-envelope lag, 21 samples) and K-weighted loudness matched to the original (-16.63 LUFS, one common scale).

- G's click: `marinas-G.wav` is G1's params (seed 98) rendered by `tools/marinas`, times 1.26619 (verified, residual 0). The original's click replays (above 300 Hz template match at 1.751, 2.360, 4.201, 4.808, 6.650, 7.257, 9.100 s) sit on G's `woodblock` knocks at bar steps 7 and 11 (588 Hz, vel .079/.083, 1.764 to 9.111 s). G's `drum` notes are not at the replays.
- Replacement: those 7 knock notes are removed (all other G notes untouched), and the hybrid-balanced model's `high` branch is added at the same times before G's own soft clip. Params only, no source samples or residuals.
- Bass: the 62 Hz sub branch is dropped (click layer only), since G's bass plays at every one of these hits.
- Timing: synth click onset (25 % of the 300 Hz highpassed envelope, 16.1 ms into the hit) placed on each removed knock's measured onset (1.7655, 2.3788, 4.2157, 4.8267, 6.6638, 7.2757, 9.1127 s). Hit starts land within 2 ms of the original matches.
- Gain: one scale makes the mean 300 Hz highpassed rms over 130 ms equal to the removed knocks' (0.0463), times G's own velocity ratio per hit (0.760 and 0.799). The original's measured replay gains (second click of each pair about 6 dB lower) are not used.
- Numbers: G and G+hybrid differ by -19.3 dB rms relative to G; loudness gains -1.930 and -1.931 dB; crest 10.23 and 10.23 dB (original 14.04); G+hybrid own lag 16 samples against 21 for G (G's lag used for both).
- Page: the same phone and dark page as test 2 (branch `m23-2-mobile-dark`), served from the `m23-2-part` worktree on port 8231.

## Test 3 result

The user said B is somewhat better, by ear; the page saved no ratings (`results-20261219T072050.json` has `complete=false`). Mapping: A = G, B = G+hybrid. So G with the hybrid click beats plain G, even though the click is only about -19 dB of the mix.

The user's note: "B 好一些 感觉 但是感觉原版里面好几层". The original hit feels like several layers, and ours does not yet. This matches the source analysis (at least 4 layer roles over 9 s, and a 5 kHz layer after 5 s). Next step: model more layers per hit, not only the click.

## Round 4 (original vs G+hybrid vs four layered-hit renders)

`tools/m24/blind_round.py` (`python -m tools.m24.blind_round`, marinas venv) builds `scratch/m24-out/blind-4/` from `scratch/m24-out/renders/`. Reference: `original.wav`. Candidates: `ghybrid` (current best) and `m24-v1` to `m24-v4`. The renders are already aligned and loudness matched (-16.63 LUFS); the builder only verifies that (within 0.1 dB) and fails otherwise.

- Blinding: the served dir has only `ref.wav` and `s1.wav` to `s5.wav` with opaque ids, and the page shuffles those into slots A to E again. The `s<n>` to candidate mapping is in `scratch/m24-out/blind-4-private/mapping.json`, outside the served dir. Do not read it before the user's verdict; unblind by joining the results file (slot to `s<n>`) with it.
- Loops: one button per hit (clip times 1.768, 2.377, 4.218, 4.825, 6.666, 7.274, 9.115 s), each from 0.1 s before to 0.5 s after.
- Serve on the LAN for a phone: `python -m tools.m23_1.blind.server --manifest scratch/m24-out/blind-4/manifest.json --host 0.0.0.0 --port 8241`.
- Tests: `python -m unittest tools.m24.test_blind_round` (synthetic wavs, no browser).
