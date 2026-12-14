#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PANEL.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -m unittest test_routes
python3 route_score.py panel.json roster.json runs/predictions.jsonl |cmp - verdict.json
python3 audit_head.py runs trace.jsonl |cmp - audit.json
python3 tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -m unittest test_bitcode
    python3 smoke_head.py
fi
