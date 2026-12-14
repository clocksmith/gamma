#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../radius:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
temp=$(mktemp -d)
export PLANE_LIB="$temp/plane.so"
trap 'rm -f "$PLANE_LIB"; rmdir "$temp"' EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -shared plane.c -o "$PLANE_LIB" -lm
