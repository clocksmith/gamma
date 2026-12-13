#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../recurrent
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
v=../../inkling_warp_v10
(cd "$v";shasum -a 256 -c ../inkling_warp_v11/upstream.sha256)
python3 -m unittest test_score
python3 score.py "$v"/train.json "$v"/validation.json "$v"/predictions.jsonl fits.jsonl results.jsonl |python3 recount.py
python3 audit.py |cmp - cost.json
python3 table.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -m unittest test_run
fi
