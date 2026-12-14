#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../query17:../signed:../duel:.. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B score_joint.py records ../query17/runs ../duel |python3 -B ../duel/replay_score.py records/verdict.json
python3 -B tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B test_joint.py
fi
