#!/bin/bash
set -euo pipefail
test ! -e gold.json
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 check_state.py
python3 assemble.py
wc -l answers.jsonl
test "$(wc -l <answers.jsonl)" -eq 384
shasum -a 256 base.jsonl prompt.jsonl check.jsonl examples.json support.json plans.json trace.json adapters.npz answers.jsonl external.json reach.json menu.json disagreement.json > predictions.sha256
