#!/bin/sh
# Rebuild a working folder from handover/ and re-run the two checks the guide names.
# Run from experiments/stone-age-decode. Opens no windows and plays no sound.
# usage: sh tools/restore_check.sh <folder with the ten sabgm_*.wav> [work folder] [python]
# Defaults: work folder scratch/work (must not exist yet), python scratch/venv/bin/python.
# See docs/technical/restore.md.
set -e
[ -n "$1" ] || { echo "usage: sh tools/restore_check.sh <folder with sabgm_*.wav> [work folder] [python]"; exit 1; }
[ -f handover/restore_workdir.sh ] || { echo "run from experiments/stone-age-decode"; exit 1; }
ORIG=$1
WORK=${2:-scratch/work}
PY=${3:-scratch/venv/bin/python}
[ -e "$WORK" ] && { echo "$WORK exists already: remove it or name another folder"; exit 1; }
for f in handover/work_audio/GAME_AUDIO_t1_drum_layer_drums4.flac handover/work_audio/GAME_AUDIO_t0_drum_layer_bars_1-20.flac \
         handover/work_audio/synth_only_t1_fm1_bass_v3_5.flac handover/midi/t1_notes13.mid handover/settings/t0/notes_B.json handover/settings/t0/notes_C.json; do
  [ -f "$f" ] || { echo "missing local input (gitignored, comes from the handover zip): $f"; exit 1; }
done
PY=$(cd "$(dirname "$PY")" && pwd)/$(basename "$PY")
sh handover/restore_workdir.sh "$WORK" "$ORIG" ../../lib/fm1-core
cd "$WORK"
echo "== t0 v2: render and score"
"$PY" -I scripts/t0try.py out/t0/t0_v2
echo "== t1 v3.5: render"
"$PY" -I scripts/render3.py out/v/t1_notes13.mid out/v/drums4.wav out/v/v35.json out/v/t1_v35.wav '{"bass_wav":"out/v/fmb_v35.wav","stems":true}'
echo "== t1 v3.5: tone score"
"$PY" -I scripts/tone.py out/v/t1_v35.wav
echo "== t1 v3.5: sha256 of the render"
shasum -a 256 out/v/t1_v35.wav out/t0/t0_v2.wav
