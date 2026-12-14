#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../complex_lora:../peft_live:../peft_check
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
(cd ../peft_live;shasum -a 256 -c SPECTRA.sha256 >/dev/null)
(cd ../complex_lora;shasum -a 256 -c RECEIPT.sha256 >/dev/null)
python3 -B report_budget.py measured |cmp - verdict.json
python3 -B tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B -c "from budget_map import *;check(alphabet_bytes('phase')==Path('alphabet.bin').read_bytes(),'alphabet identity')"
    python3 -B test_budget.py
fi
