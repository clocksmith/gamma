#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../query:../coupling:../signed:../duel:..
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c FROZEN.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -m unittest test_turn test_decide
python3 guard_judge.py observed ../query ../duel/manifest.json ../signed/retain.json additional.json|cmp - observed/verdict.json
python3 tables_guard.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
    python3 -m unittest test_grid
    python3 smoke_guard.py
fi
