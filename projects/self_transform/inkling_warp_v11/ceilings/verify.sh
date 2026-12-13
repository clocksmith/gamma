#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 LOCK.sha256
python3 solve.py |cmp - bounds.json
python3 check.py |cmp - counts.json
python3 -m unittest test_check
python3 table.py |cmp - TABLES.md
