#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../phase_protect:../phase_many:../phase_bank:../phase_fourth:../native_library:../factor_entropy:../phase_rate:../native_gauge:../native_phase:../peft_live:../peft_check
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
export CELLS_LIB="$work/blocks.so" FACTOR_LIB="$work/field.so"
cleanup() {
    if test -f "$CELLS_LIB";then unlink "$CELLS_LIB";fi
    if test -f "$FACTOR_LIB";then unlink "$FACTOR_LIB";fi
    rmdir "$work"
}
trap cleanup EXIT
cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared ../phase_stream/wide.c band.c -o "$CELLS_LIB" -lm
cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared ../factor_entropy/code.c -o "$FACTOR_LIB" -lm
