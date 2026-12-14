#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
(cd ../phase_response;shasum -a 256 -c RECEIPT.sha256 >/dev/null)
python3 -B test_bounds.py
python3 -B replay_rank.py measured ../phase_response|cmp - verdict.json
python3 -B tables.py |cmp - TABLES.md
python3 -B tighten.py |cmp - confirm_extra.json
