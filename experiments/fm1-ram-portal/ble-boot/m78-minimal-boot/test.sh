#!/bin/sh
# Offline checks for M78. Run from experiments/fm1-ram-portal. Never loads or flashes anything.
#   sh ble-boot/m78-minimal-boot/test.sh                       host tests only
#   TOOLCHAIN=<PI32v2 llvm bin> sh ble-boot/m78-minimal-boot/test.sh      + RAM image build + audit
#   ... RF_OBJECT=<both.o> RF_TABLES=<dir> sh ...                         + 16 KiB size check
set -eu
python3 -B -m unittest discover -s ble-boot/m78-minimal-boot/host
if [ -n "${TOOLCHAIN-}" ]; then
    python3 -B ble-boot/m78-minimal-boot/build.py ram "$TOOLCHAIN"
    if [ -n "${RF_OBJECT-}" ]; then
        python3 -B ble-boot/m78-minimal-boot/build.py size "$TOOLCHAIN" "$RF_OBJECT" "${RF_TABLES:?}"
    fi
    python3 -B ble-boot/m78-minimal-boot/audit.py
fi
