#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash capture_lock.sh|cmp - CAPTURE.sha256
bash fit_lock.sh|cmp - FIT.sha256
shasum -a 256 -c FIT.sha256
(cd ../complex_budget;shasum -a 256 -c RECEIPT.sha256 >/dev/null)
(cd ../peft_live;shasum -a 256 -c SPECTRA.sha256 >/dev/null)
python3 -B identity.py |cmp - identity.json
python3 -B check_capture.py |cmp - checks/verdict.json
python3 -B score_response.py measured |python3 ../duel/replay_score.py verdict.json
python3 -B tables.py |cmp - TABLES.md
if [[ "${WITH_TENSORS:-0}" == 1 ]];then
    python3 -B test_capture.py
    python3 -B test_response.py
fi
