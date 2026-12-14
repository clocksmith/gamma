#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../signed:../duel:..
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PLAN.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -m unittest test_decisions test_table_cs
for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    python3 trace_check.py runs "$g" ../duel/panels.json|python3 ../duel/replay_score.py "runs/$g.receipt.json"
done
python3 decision_check.py runs ../duel ../signed ../duel/manifest.json ../signed/retain.json|python3 ../duel/replay_score.py verdict.json
python3 table_cs.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
    python3 -m unittest test_fit_step test_pair_map test_window
    python3 smoke_pipe.py
fi
