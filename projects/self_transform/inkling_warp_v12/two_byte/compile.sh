#!/usr/bin/env bash
set -euo pipefail
# Run in a subshell. No GPU used for these tests.
: "${PRODUCT_LIB:?destination for the CPU library}"
here="$(cd "$(dirname "$0")" && pwd)"
flags=(-std=c11 -fPIC -O3 -shared -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off)
if test "$(uname -s)" = Darwin;then
  cc "${flags[@]}" "$here/product.c" -lm -o "$PRODUCT_LIB"
else
  gcc "${flags[@]}" -fopenmp -march=native -mprefer-vector-width=512 "$here/product.c" -lm -o "$PRODUCT_LIB"
fi
