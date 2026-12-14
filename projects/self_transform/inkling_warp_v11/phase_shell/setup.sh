#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=.:../fold
work_math=$(mktemp -d)
export ORBIT_LIB="$work_math/row.so"
cleanup_math(){
    if test -f "$ORBIT_LIB";then unlink "$ORBIT_LIB";fi
    rmdir "$work_math"
}
trap cleanup_math EXIT
cc -shared -fPIC -std=c11 -Wall -Wextra -Werror -O3 carrier.c -o "$ORBIT_LIB"
