#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
python3 -B check_grid.py generated.json
if test "${WITH_TENSORS:-0}" = 1; then
    d=$(mktemp -d)
    trap 'rm -f "$d"/{pair.so,replay.json};rmdir "$d"' EXIT
    export LIFT="$d/pair.so"
    cc -O3 -std=c11 -Wall -Wextra -Werror -fPIC -shared pair.c -o "$LIFT"
    nice -n 10 python3 -B test_grid.py
    nice -n 10 python3 -B smoke.py >"$d/replay.json"
    python3 -B check_grid.py generated.json "$d/replay.json"
fi
