set -eu
mkdir -p scratch/m60
d=$(mktemp -d scratch/m60/check.XXXXXX)
clang -O2 -Wall -Wextra -Werror -fsanitize=undefined,bounds -fno-sanitize-recover=all \
    m60/wifi/check.c -o "$d/check"
"$d/check"
