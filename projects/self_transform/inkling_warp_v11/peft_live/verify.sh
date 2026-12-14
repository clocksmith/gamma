#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../peft_check PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
shasum -a 256 -c SPECTRA.sha256
python3 -B spectrum_check.py |cmp - geometry.json
python3 -B spectrum_check.py --table |cmp - SPECTRA.md
python3 -B spectrum_check.py --check-live |cmp - crosscheck.json
python3 -B peft_score.py receipts ../peft_check ../signed/retain.json |python3 -B ../duel/replay_score.py receipts/verdict.json
python3 -B tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B test_peft.py
fi
