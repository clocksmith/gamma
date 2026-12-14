#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../factor_entropy:../peft_live:../peft_check
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
temp_four=$(mktemp -d)
export FACTOR_LIB="$temp_four/field.so"
cleanup_four() {
    if test -f "$FACTOR_LIB";then unlink "$FACTOR_LIB";fi
    rmdir "$temp_four"
}
trap cleanup_four EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared ../factor_entropy/code.c -o "$FACTOR_LIB" -lm
