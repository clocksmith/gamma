#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
shasum -a 256 -c RESTART.sha256
shasum -a 256 -c FIRST.sha256
export PYTHONPATH=.:../phase_four:../phase_prices
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -B tables_fit.py |cmp - TABLES.md
nice -n 10 python3 -B certificate.py |cmp - verdict.json
if test "${WITH_TENSORS:-0}" = 1;then
    nice -n 10 python3 -B test_choose.py
    nice -n 10 python3 -B once.py |cmp - agreement.json
fi
