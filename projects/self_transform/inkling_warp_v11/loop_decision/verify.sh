#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B test_loop.py
python3 -B loop_judge.py observed positive | cmp - observed/check-positive.json
if [[ -e observed/without.json ]]; then
    python3 -B loop_judge.py observed site | cmp - observed/check-site.json
fi
python3 -B loop_judge.py observed end | cmp - observed/verdict.json
python3 -B loop_tables.py | cmp - TABLES.md
if [[ "${WITH_TENSORS:-0}" == 1 ]]; then
    export PYTHONPATH=.:../radius:../complex_budget:../complex_lora:../peft_live:../peft_check:../duel
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    nice -n 10 python3 -B test_grid.py
fi
python3 -B format_audit.py | cmp - conditional.json
