#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
export LIB_NARROW=$w/narrow.so
export PYTHONPATH=$PWD/../float_merge:$PWD/../response PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
flags=(-std=c11 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -O3 -shared -fPIC)
case "$1" in
  --direct|--test)
    cc "${flags[@]}" -frounding-math test_cells.c -lm -o "$LIB_NARROW"
    if [ "$1" = --direct ]; then
       python3 -B direct.py --direct
    else
       python3 -B challenge.py
    fi
    ;;
  --stream)
    cc "${flags[@]}" live.c -lm -o "$LIB_NARROW-live"
    python3 -B live.py --stream
    ;;
  *) exit 2 ;;
esac
