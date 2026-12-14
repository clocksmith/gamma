#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B grade_sizes.py measured |cmp - verdict.json
python3 -B tables_bank.py |cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    source setup.sh
    python3 -B codes.py |cmp - decoder.json
    nice -n 10 python3 -B check_relax.py
    nice -n 10 python3 -B test_bank.py
fi
