#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
work=$(mktemp -d)
export PC1_LIB="$work/certify.so"
drop_graph_lib() {
    if test -f "$PC1_LIB";then unlink "$PC1_LIB";fi
    rmdir "$work"
}
trap drop_graph_lib EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared certify.c -o "$PC1_LIB"
