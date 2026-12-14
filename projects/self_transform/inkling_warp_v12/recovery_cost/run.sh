#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/bounds.so";rmdir "$tmp"' EXIT
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
export COUNTER="$tmp/bounds.so" PYTHONPATH="$PWD/../float_merge"
cc -fPIC -shared -O3 -std=c11 -ffp-contract=off -fno-fast-math -Werror -Wall -Wextra count.c -lm -o "$COUNTER"
nice -n 14 python3 -B measure.py "$1"
