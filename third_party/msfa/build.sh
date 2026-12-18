#!/bin/sh
# Build libfm1emu.dylib next to this script. Usage: build.sh OUTPUT.dylib
set -e
cd "$(dirname "$0")"
c++ -O2 -std=c++14 -shared -fPIC -w -o "$1" \
  fm1emu.cc dx7note.cc env.cc exp2.cc fm_core.cc fm_op_kernel.cc freqlut.cc \
  lfo.cc patch.cc pitchenv.cc sin.cc
