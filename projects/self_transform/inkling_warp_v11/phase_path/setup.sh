#!/bin/bash
# Source in the current shell. Only the temporary compiled path-search library is removed on exit.
set -euo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
path_temp=$(mktemp -d)
export PATH_SEARCH="$path_temp/pt.so"
trap 'rm -f "$PATH_SEARCH";rmdir "$path_temp"' EXIT
cc -O3 -std=c11 -fPIC -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror -shared search.c -o "$PATH_SEARCH" -lm
