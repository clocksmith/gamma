#!/usr/bin/env bash
set -euo pipefail
: "${REGISTER_LIB:?destination}"
here="$(cd "$(dirname "$0")" && pwd)"
t=$(mktemp -d)
trap 'rm -f "$t/registered.h" "$t/wide.h" "$t/kernel.c";rmdir "$t"' EXIT
python3 -B "$here/build_registry.py" "$t"
flags=(-I "$here/../narrow_cpu" -std=c11 -fPIC -O3 -shared -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off)
if test "$(uname -s)" = Darwin;then
  cc "${flags[@]}" "$t/kernel.c" -lm -o "$REGISTER_LIB"
else
  gcc "${flags[@]}" -fopenmp -march=native -mprefer-vector-width=512 "$t/kernel.c" -lcrypto -lm -o "$REGISTER_LIB"
fi
