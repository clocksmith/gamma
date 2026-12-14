#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../native_gauge:../native_phase:../peft_live:../peft_check
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
export CELLS_LIB="$work/three.so"
trap 'rm -f "$CELLS_LIB";rmdir "$work"' EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared three.c -o "$CELLS_LIB" -lm
