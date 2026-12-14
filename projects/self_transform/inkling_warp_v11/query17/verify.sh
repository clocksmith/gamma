#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../signed:../duel:.. PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
for receipt in runs/*.receipt.json;do
    g="$(basename "$receipt" .receipt.json)"
    python3 -B q17_score.py "$g" runs ../duel/runs ../duel |python3 -B ../duel/replay_score.py "$receipt"
done
python3 -B table_query17.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B test_q17.py
    python3 -B smoke_q17.py
fi
