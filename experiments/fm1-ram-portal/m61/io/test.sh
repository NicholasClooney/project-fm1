#!/bin/sh
set -eu
mkdir -p scratch
out=$(mktemp -d scratch/m61-io.XXXXXX)
clang -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined,bounds \
  -fno-sanitize-recover=all m61/io/io.c m61/io/test.c -o "$out/check"
"$out/check"
