#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../coupling:../signed:../duel:..
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PLAN.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -m unittest test_query_score
for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    python3 query_audit.py "$g" runs ../duel/panels.json|python3 ../duel/replay_score.py "runs/$g.receipt.json"
done
python3 query_score.py runs ../duel ../signed ../coupling|python3 ../duel/replay_score.py verdict.json
python3 table_query.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
    python3 -m unittest test_query
    python3 smoke_query.py
fi
