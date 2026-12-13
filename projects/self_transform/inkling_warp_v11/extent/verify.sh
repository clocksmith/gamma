#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../field_check
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c FROZEN.sha256
sed 's@  independent_fields.py$@  ../field_check/independent_fields.py@' LOCK.sha256 |shasum -a 256 -c -
python3 test_proof.py
python3 check.py distance.json
python3 table.py |cmp - TABLES.md
if [[ ${REBUILD_WEIGHTS:-0} == 1 ]];then
    python3 bound.py |cmp - distance.json
    python3 check.py distance.json --rebuild |cmp - independent.json
fi
