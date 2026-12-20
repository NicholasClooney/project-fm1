#!/bin/sh
set -eu
mkdir -p scratch
out=$(mktemp -d scratch/m68-radio.XXXXXX)
clang -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined,bounds \
  -fno-sanitize-recover=all m61/io/io.c m68/radio/radio.c m68/radio/test.c -o "$out/check"
"$out/check"
