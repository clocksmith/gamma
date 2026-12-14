#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
workspace="$(mktemp -d)"
export PATH_LIB="$workspace/turn.so"
clean_phase_channel() {
    if test -f "$PATH_LIB";then unlink "$PATH_LIB";fi
    rmdir "$workspace"
}
trap clean_phase_channel EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared turn.c -o "$PATH_LIB"
