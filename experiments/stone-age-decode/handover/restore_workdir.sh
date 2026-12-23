#!/bin/sh
# Rebuild the working folder the scripts expect, anywhere on disk.
# usage: sh restore_workdir.sh <new working folder> <folder holding the ten original sabgm_*.wav> [path to project-fm1/lib/fm1-core]
# The scripts were written against /home/user/sa and /mnt/project-files/stone-age-music; this copies them and rewrites both prefixes.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
[ -n "$1" ] && [ -n "$2" ] || { echo "usage: sh restore_workdir.sh <new working folder> <folder with sabgm_*.wav> [fm1-core folder]"; exit 1; }
mkdir -p "$1"; W=$(cd "$1" && pwd); ORIG=$(cd "$2" && pwd)
mkdir -p "$W/audio" "$W/scripts" "$W/out/v" "$W/out/t0" "$W/fm1sim" "$W/export/t1" "$W/export/t0" "$W/export/review"
for f in "$HERE"/scripts/*; do
  sed -e "s#/mnt/project-files/stone-age-music#$W/export#g" -e "s#/home/user/sa#$W#g" "$f" > "$W/scripts/$(basename "$f")"
done
for t in s1 b0 b1 t0 t1 f0 f1 d0 d1 d2; do
  [ -f "$ORIG/sabgm_$t.wav" ] && cp "$ORIG/sabgm_$t.wav" "$W/audio/" || echo "missing original: sabgm_$t.wav (the tone scores need all ten)"
done
cp "$HERE"/settings/*.* "$W/out/v/"; cp "$HERE"/settings/t0/* "$W/out/t0/"; cp "$HERE"/midi/*.mid "$W/out/v/"
ffmpeg -y -loglevel error -i "$HERE/work_audio/GAME_AUDIO_t1_drum_layer_drums4.flac" -c:a pcm_s16le "$W/out/v/drums4.wav"
ffmpeg -y -loglevel error -i "$HERE/work_audio/GAME_AUDIO_t0_drum_layer_bars_1-20.flac" -c:a pcm_s16le "$W/out/t0/t0_b2_drums.wav"
ffmpeg -y -loglevel error -i "$HERE/work_audio/synth_only_t1_fm1_bass_v3_5.flac" -c:a pcm_s16le "$W/out/v/fmb_v35.wav"
if [ -n "$3" ]; then
  cp "$3/emu.py" "$W/fm1sim/"; mkdir -p "$W/fm1sim/third_party" "$W/fm1sim/build"; cp -r "$3/third_party/msfa" "$W/fm1sim/third_party/"
  case "$(uname)" in
    Linux) (cd "$W/fm1sim/third_party/msfa" && c++ -O2 -std=c++14 -shared -fPIC -w -include stddef.h -include stdint.h -include string.h -o "$W/fm1sim/build/libfm1emu.dylib" *.cc) ;;
    *) echo "On a Mac the simulator builds itself on first use (see emu.py)." ;;
  esac
fi
echo "Working folder ready: $W"
echo "Check t0 v2:  cd $W && python3 -I scripts/t0try.py -"
echo "Check t1 v3.5: cd $W && python3 -I scripts/render3.py out/v/t1_notes13.mid out/v/drums4.wav out/v/v35.json out/v/t1_v35.wav '{\"bass_wav\":\"out/v/fmb_v35.wav\",\"stems\":true}' && python3 -I scripts/tone.py out/v/t1_v35.wav"
