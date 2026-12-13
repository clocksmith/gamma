#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c LOCK.sha256 MAPPED.sha256 MECHANICS.sha256
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/cp01"
cp generate.py "$tmp/"
cp cp01/make.py "$tmp/cp01/"
(cd "$tmp"; python3 generate.py; python3 cp01/make.py)
for file in train validation prompts cp01/data cp01/tasks; do cmp "$file.json" "$tmp/$file.json"; done
python3 -m unittest test_judge
python3 validate.py | cmp - coverage.json
python3 judge.py prompts.json train.json validation.json predictions.jsonl | cmp - verdict.json
python3 receipts.py |cmp - cost.json
python3 ordering.py |cmp - ordering.json
python3 check_bounds.py
python3 report.py |cmp - TABLES.md
if [[ ${TORCH_CHECKS:-0} == 1 ]]; then
    python3 tree_test.py
    bash cp01/check_mechanics.sh
fi
cd cp01
shasum -a 256 -c LOCK.sha256
python3 -m unittest test_score test_codec
python3 controls.py | cmp - direct.json
python3 size.py | cmp - bytes.json
python3 score.py data.json scores.jsonl | cmp - verdict.json
python3 account.py | cmp - account.json
python3 prior.py | cmp - prior.json
python3 table.py | cmp - TABLES.md
