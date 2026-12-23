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
# With all ten originals built
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node markers.js ../scratch/site)
```

See [experiment docs](docs/README.md) for the review workflow's status.
