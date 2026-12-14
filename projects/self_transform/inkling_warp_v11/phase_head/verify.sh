#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
shasum -a 256 -c REPEAT.sha256
python3 -B compare_logger.py | cmp - agreement.json
python3 -B tables_head.py |cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
   source build.sh
   nice -n 10 python3 -B -m unittest test_native test_fit
fi
