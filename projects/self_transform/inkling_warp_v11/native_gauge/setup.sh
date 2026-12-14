#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../native_phase:../radius:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
temp=$(mktemp -d)
export CELLS_LIB="$temp/cells.so"
trap 'rm -f "$CELLS_LIB"; rmdir "$temp"' EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -ffp-contract=off -fPIC -shared ../native_phase/cells.c -o "$CELLS_LIB" -lm
