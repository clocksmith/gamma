#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c LOCK.sha256 archive/lock.sha256 recurrent/check.sha256 geometry/lock.sha256 facts/lock.sha256
v11=$PWD
(cd ../inkling_warp_v10 && shasum -a 256 -c "$v11/upstream.sha256")
python3 make.py |cmp - data.json
python3 coverage.py |cmp - coverage.json
python3 facts/questions.py |cmp - facts/inputs.json
python3 archive/audit.py |cmp - archive/summary.json
python3 recurrent/recount.py |cmp - recurrent/audit.json
python3 -m unittest test_score test_facts geometry.test_check
python3 geometry/check.py | cmp - geometry/results.json
python3 score.py data.json margins.jsonl |cmp - verdict.json
python3 analysis.py |cmp - account.json
python3 report.py |cmp - TABLES.md
python3 compare.py |cmp - CASES.md
python3 judge_facts.py data.json margins.jsonl facts/margins.jsonl |cmp - facts/verdict.json
python3 facts/ledger.py |cmp - facts/cost.json
python3 facts/table.py |cmp - facts/TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -m unittest recurrent.test_solver
    OPENBLAS_NUM_THREADS=1 python3 lexical.py |cmp - text.jsonl
fi
