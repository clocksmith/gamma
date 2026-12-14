#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../native_library:../native_gauge:../native_phase:../peft_live:../peft_check
export VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export tmp=$(mktemp -d)
trap 'rm -f "$FACTOR_LIB";rmdir "$tmp"' EXIT
export FACTOR_LIB="$tmp/factor.so"
cc -Wall -Wextra -Werror -O3 -std=c11 -fPIC -shared code.c -o "$FACTOR_LIB"
