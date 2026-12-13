#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=.. PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
sed -E 's/  (prepare.sh|upstream.sha256|score.py|test_score.py|coverage.py|lexical.py)$/  ..\/\1/' LOCK.sha256 | shasum -a 256 -c -
python3 make.py |cmp - data.json
python3 audit.py |cmp - balance.json
python3 ../coverage.py |cmp - coverage.json
python3 ../score.py data.json margins.jsonl |python3 compare_verdict.py
python3 ../analysis.py |cmp - account.json
python3 ../report.py |cmp - TABLES.md
python3 ../compare.py |cmp - CASES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    export OPENBLAS_NUM_THREADS=1
    python3 ../lexical.py |cmp - text.jsonl
    python3 role.py |cmp - role.jsonl
fi
shasum -a 256 -c focus/lock.sha256
python3 focus/strip_input.py |cmp - focus/input.jsonl
python3 focus/verify.py |cmp - focus/results.json
python3 focus/table.py |cmp - focus/TABLES.md
