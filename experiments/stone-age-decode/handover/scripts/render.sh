#!/bin/bash
# render.sh in.mid out.wav [soundfont] [gain]
SF=${3:-/usr/share/sounds/sf2/FluidR3_GM.sf2}
fluidsynth -ni -g ${4:-0.8} -r 44100 -o synth.reverb.active=1 -o synth.chorus.active=1 -F "$2" "$SF" "$1" >/dev/null 2>&1
