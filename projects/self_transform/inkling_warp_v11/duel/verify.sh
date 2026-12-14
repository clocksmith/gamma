#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=..
shasum -a 256 -c RECEIPT.sha256
bash lock.sh | cmp - LOCK.sha256
python3 prepare_inputs.py
python3 -m unittest test_duel
work=$(mktemp -d)
trap 'rm -f "$work/fits.jsonl" "$work/results.jsonl";rmdir "$work"' EXIT
python3 collect.py runs "$work"
for f in results fits;do cmp "$work/$f.jsonl" "$f.jsonl";done
python3 score_duel.py manifest.json fits.jsonl results.jsonl |python3 replay_score.py verdict.json
python3 table_duel.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    OMP_NUM_THREADS=1 python3 -m unittest test_train
    for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
        python3 check_control.py "$g" |python3 replay_score.py "runs/$g.receipt.json"
    done
fi
