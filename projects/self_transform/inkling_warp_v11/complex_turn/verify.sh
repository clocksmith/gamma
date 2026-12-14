#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../complex_lora:../peft_live:../peft_check:../duel OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B choices.py |cmp - choices.json
if [[ "${WITH_TENSORS:-0}" == 1 ]];then python3 -B test_turn.py; fi
python3 -B turn_score.py observed "$PWD" |python3 -B ../duel/replay_score.py observed/verdict.json
python3 -B tables.py |cmp - TABLES.md
