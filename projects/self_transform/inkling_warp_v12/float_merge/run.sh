#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=$PWD/../response PYTHONDONTWRITEBYTECODE=1 LIB_MERGE=$w/merge.so
cc -std=c11 -fno-fast-math -ffp-contract=off -frounding-math -Wall -Wextra -Werror -O3 -shared -fPIC change.c -lm -o "$LIB_MERGE"
case "$1" in
 --finite) python3 -B finite.py ;;
 --stream) python3 -B measure_float.py --stream ;;
 *) exit 2 ;;
esac
