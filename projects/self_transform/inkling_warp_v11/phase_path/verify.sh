#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=.:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
shasum -a 256 -c RECEIPT.sha256
bash synthetic_lock.sh|cmp - SYNTHETIC.sha256
bash public_lock.sh|cmp - PUBLIC.sha256
(cd ../complex_budget && shasum -a 256 -c RECEIPT.sha256 >/dev/null)
python3 -B pt_grade.py measured |cmp - verdict.json
python3 -B pt_tables.py train |cmp - SYNTHETIC.md
python3 -B pt_tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 || ${WITH_PATHS:-0} == 1 ]];then
    source setup.sh
    python3 -B pt_check.py learned |cmp - synthetic.json
    if [[ ${WITH_TENSORS:-0} == 1 ]];then
        python3 -B test_path.py
        python3 -B test_packet.py
    fi
fi
