#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../native_gauge:../native_phase:../peft_live:../peft_check:../radius:../complex_lora:../duel
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
export CELLS_LIB="$work/joint.so"
trap 'rm -f "$CELLS_LIB"; rmdir "$work"' EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -shared -fPIC strip.c paths.c -o "$CELLS_LIB" -lm
