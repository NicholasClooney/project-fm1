# Blind listening page

A local page for judging M23-1 percussion candidates by ear without knowing which is which. It lives in `tools/m23_1/blind/` and needs only Python (numpy, scipy) and a browser. Audio and results stay git-ignored under `scratch/m23-1-out/`.

## Run

```sh
# placeholder audio from the G baseline (4 variants of one 8 s segment), once
scratch/marinas-lab/venv/bin/python tools/m23_1/blind/make_placeholder.py
# serve a manifest; open the printed URL
scratch/marinas-lab/venv/bin/python tools/m23_1/blind/server.py --manifest scratch/m23-1-out/blind-placeholder/manifest.json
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
- Tests (`python -m unittest tools/m23_1/blind/test_blind.py`) run the server in-process with synthetic wavs; no browser opens. The page script is only syntax-checked (`node --check`), so open it once by hand after changing `app.js`.

## Test 1 (original vs G vs latest)

`make_test1.py` builds `scratch/m23-1-out/blind-1/` (run it from the repo root or a worktree): every file is cut 30 ms before the first flute note (9.73 s, from the Marinas score), 10 ms fade-out, G and latest are shifted earlier by their onset-envelope lag against the original (whole samples), then all three get the same K-weighted loudness. Latest goes through the same single soft clip as G (audit stage G), not the shipped separately clipped mix. `build-report.json` holds the lags, LUFS and crest numbers. The manifest `loops` list adds one-click loop buttons; `server.py --host 0.0.0.0` serves the page to a phone on the LAN.
