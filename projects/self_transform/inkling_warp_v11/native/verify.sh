#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
for lock in FIRST SECOND SIDE SIDE_CHECK;do shasum -a 256 -c "$lock.sha256";done
awk '$2 !~ /f32$/' PROJECTION.sha256 | shasum -a 256 -c -
awk '$2 ~ /f32$/' PROJECTION.sha256 | (cd ../../inkling_warp_v10;shasum -a 256 -c -)
python3 report.py |cmp - TABLES.md
if [[ ${FULL_ALPHABET:-0} == 1 ]];then
    python3 -m unittest test_half test_matrices
    python3 alphabet.py |cmp - first.json
    python3 strict.py |cmp - second.json
    python3 verify_half.py |cmp - counts.json
    bash exhaust.sh |cmp - exhaustive.json
fi
