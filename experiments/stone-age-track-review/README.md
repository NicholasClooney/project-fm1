# Track review

Compare a Stone Age Online recording with a rebuild by ear. Pick a track and version, switch between the original and the rebuild, or use On and Solo to isolate instruments. Click a piano-roll note, loop a passage and leave a timed comment. Local comments stay in this browser at this address.

## Listen locally

Run from this folder. The included catalog describes t1 v3.4. Audio stays private. Restore its seven files from the original source archive, then open http://127.0.0.1:8784/ after starting the server.

```sh
unzip -j ~/Downloads/track-review-source.zip 'track-review/site/data/t1/v3_4/*.mp3' -d site/data/t1/v3_4
python3 -I -m http.server 8784 --bind 127.0.0.1 --directory site
```

Fonts, scripts, track data and audio are served locally. Install Git LFS and run `git lfs pull` from the repository root if your checkout contains font pointers. IBM Plex Sans and Mono (400, 500 and 600) are bundled from Google Fonts under the [SIL Open Font License 1.1](site/fonts/OFL.txt).

## Add a local version

Use a complete review export from [stone-age-decode](../stone-age-decode/README.md). Check that t1_notes.json names only local MP3 basenames for the original and each part. A note list alone is insufficient. For t0 use t0_notes.json and change the prefix to t0.

Install ffmpeg (including ffprobe). This is a uv member. While fm1-ram-portal blocks workspace resolution, use a separate environment. Start with a fresh scratch/site once, then repeat only the build step per export.

```sh
mkdir -p scratch
cp -R site scratch/site
uv venv --no-project --python 3.12 scratch/venv
uv pip install -p scratch/venv/bin/python numpy
scratch/venv/bin/python -I tools/build_data.py /path/to/export scratch/site --prefix t1
python3 -I -m http.server 8784 --bind 127.0.0.1 --directory scratch/site
```

The builder updates the local catalog and measures MP3 lead-in. The last version added for a track opens first. Keep this copy private.

## Mark entrances on original recordings

Use the same Python environment and ffmpeg as above. Run this after adding rebuilds to reuse their bar grids. Start with a fresh directory for originals alone, or use the existing scratch/site to keep its rebuilds. Copy the page and fonts once.

```sh
mkdir -p scratch/site
cp -R site/app.js site/index.html site/fonts scratch/site/
scratch/venv/bin/python -I tools/build_data.py ../../scratch/stoneage-orig scratch/site --originals
python3 -I -m http.server 8792 --bind 127.0.0.1 --directory scratch/site
```

Provide `sabgm_<id>.wav` for t0, t1, f0, f1, d0, d1, d2, b0, b1 and s1. Select Original under Version for a single waveform. Tracks without a grid use seconds only. Bar stepping and loops require a grid.

Tap New part here or press M to mark an entrance while listening. Tap a numbered flag to edit or delete it. Drag horizontally to move it without seeking or snapping. The time and available bar number appear while dragging. Release to save. Add note (N) pauses and opens the editor at the playhead. Enter saves, Shift+Enter inserts a line, Escape or an outside click discards. Space toggles playback outside text fields.

At 900 px and above the notes panel scrolls independently beside the timeline. On phones it sits below. Tap an entry to seek and edit. Copy all copies the current track and version in time order, including completed entries. On plain HTTP the page tries copying the selected text and leaves it selected for manual copying if needed. Copy notes in the export section still includes open notes across versions.

Export all as JSON includes completed notes for the selected track. The file has a `track` ID and a `notes` array. Each item includes `seconds`, one-based `bar` (null without a grid), `kind` (`part` or `note`) and `text`. Import into the matching track to merge entries. Reimporting skips matching kind, time, text, lane and note. Browser storage is separate for each address, including the port.

## Listening queue

One list of everything waiting for the ear, on the same site at `queue.html`. Each item has its mission, one question, a default, files to play and A / B / same buttons with an optional note. Each answer is saved at once to `scratch/verdicts.jsonl` by the page's own server, so nothing is pasted back. Copy all remains as a fallback. Audio and verdicts stay in `scratch/`, out of Git.

```sh
python3 -I tools/queue_server.py --bind 127.0.0.1 --port 8799   # then open http://127.0.0.1:8799/queue.html
```

Add an item with one command. `--ref` is played before A and B, `--default` applies if no answer comes, and a round that failed its automatic check is still added, with `--check-status fail`:

```sh
python3 -I tools/queue_add.py --mission M95 --question "Which conga is closer to the original?" \
  --ref original.m4a --a ours.m4a --b other.m4a --default A --check "template distance 6.3 dB" --check-status pass
python3 -I tools/queue_import_m95.py ~/Desktop/stone-age-listen/t1-v3.6-sampledrums/review   # M95's two-bar review as items
python3 -I tools/queue_import_m95.py <review> --round r2   # after a rebuild: old items become superseded, hidden but kept
```

Copy answers that have stood for 10 minutes into the [ear-verdict ledger](../stone-age-decode/docs/research/ear-verdicts.md), then commit the ledger:

```sh
python3 -I tools/verdicts_settle.py --dry-run
python3 -I tools/verdicts_settle.py
```

### Entrance marks

The Entrances tab shows where the agent thinks a new sound enters, on a timeline with a clip of the moment and a clip of only the new bands. Answer each with New instrument, Same as an earlier one (pick which) or Not new, and name it if you like. Build the marks for a track from its wav (needs numpy, see the venv above):

```sh
scratch/venv/bin/python -I tools/entrances.py ../../scratch/stoneage-orig/sabgm_t0.wav --track t0 --bar-seconds 2.4485
```

File formats, endpoints and the optional tmux-ask note are in [docs/technical/listening-queue.md](docs/technical/listening-queue.md). How the marks did on t0 is in [docs/research/entrance-marks-t0.md](docs/research/entrance-marks-t0.md).

## Test changes

Use Node.js, ffmpeg and the restored v3.4 files. All checks run headlessly with a simulated audio clock.

```sh
mkdir -p scratch
npm install --prefix scratch --no-save jsdom@29 canvas@3 playwright
scratch/node_modules/.bin/playwright install chromium --only-shell
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node run.js)
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node scrub.js)
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node --expose-gc perf.js)
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node markers.js)
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node panel.js)
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node queue.js)
scratch/venv/bin/python -I -m unittest discover -s tests -p 'test_*.py'   # queue and entrance marks; jsdom and numpy only
# With all ten originals built
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node markers.js ../scratch/site)
```

See [experiment docs](docs/README.md) for the review workflow's status.
