#!/bin/sh
set -eu
base=${1:?pass the M57 experiment directory}
p=ble-boot/m61-joint/shutdown
q=$base/m53/protocol
mkdir -p scratch
d=$(mktemp -d scratch/shutdown.XXXXXX)
clang -Oz -Wall -Wextra -Werror -I"$base" -c "$p/shutdown.c" -o "$d/shutdown.o"
clang -O2 -Wall -Wextra -Werror -fsanitize=undefined,bounds -fno-sanitize-recover=all \
    -I"$base" "$p/check.c" "$q/link.c" "$q/probe.c" -o "$d/check"
"$d/check"
