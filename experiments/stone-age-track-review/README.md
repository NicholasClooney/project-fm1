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

## Test changes

Use Node.js, ffmpeg and the restored v3.4 files. Both checks run headlessly with a simulated audio clock. Run them separately. The click check in run.js still targets 50% of the viewport while the playhead is at 40%, so that assertion currently fails.

```sh
mkdir -p scratch
npm install --prefix scratch --no-save jsdom@29 canvas@3
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node run.js)
(cd tests && NODE_PATH="$PWD/../scratch/node_modules" node scrub.js)
```

See [experiment docs](docs/README.md) for the review workflow's status.
