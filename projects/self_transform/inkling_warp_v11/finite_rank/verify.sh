#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../decision_rank:../fold OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PLAN.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B assess.py ../bithead .|cmp - verdict.json
python3 -B tables.py|cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then python3 -B test_finite.py;fi
if test -n "${MODEL:-}" && test "${WITH_CHECKPOINT:-0}" = 1;then
    python3 -B assess.py ../bithead . --checkpoint|cmp - verdict.json
fi
