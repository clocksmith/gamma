#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../radius:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
temp=$(mktemp -d)
export FINITE_LIB="$temp/finite.so"
trap 'rm -f "$FINITE_LIB"; rmdir "$temp"' EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared finite.c -o "$FINITE_LIB" -lm
