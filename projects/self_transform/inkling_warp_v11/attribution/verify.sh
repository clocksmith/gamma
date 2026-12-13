#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=..
shasum -a 256 -c RECEIPT.sha256
(cd ..; shasum -a 256 -c attribution/lock.sha256; shasum -a 256 -c attribution/checkers.sha256)
python3 -m unittest test_split test_independent
python3 independent.py ../../inkling_warp_v10/train.json ../revisit/fits.jsonl |cmp - independent.json
python3 split.py |cmp - values.json
python3 table.py |cmp - TABLES.md
