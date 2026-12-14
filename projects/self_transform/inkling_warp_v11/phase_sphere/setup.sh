#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../complex_lora:../peft_live:../peft_check:../duel
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
temp=$(mktemp -d)
export TURN_LIB="$temp/sphere.so"
trap 'rm -f "$TURN_LIB"; rmdir "$temp"' EXIT
cc -std=c11 -O3 -ffp-contract=off -Wall -Wextra -Werror -fPIC -shared sphere.c certificate.c -o "$TURN_LIB" -lm
