#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../phase_response:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B judge.py measured|cmp - verdict.json
python3 -B tables.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B test_radial.py
    python3 -B smoke.py
fi
