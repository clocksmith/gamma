#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B grade_pen.py |cmp - verdict.json
python3 -B tables_pen.py |cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
    nice -n 10 python3 -B test_pen.py
fi
