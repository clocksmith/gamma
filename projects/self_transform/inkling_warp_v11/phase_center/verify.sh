#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c LOCK.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B judge_center.py |cmp - verdict.json
python3 -B tables_center.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    source setup.sh
    nice -n 10 python3 -B -m unittest test_center
fi
