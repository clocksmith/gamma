#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B audit_pivot.py |cmp - verdict.json
python3 -B tables_pivot.py |cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    source setup.sh
    nice -n 10 python3 -B test_pivot.py
    nice -n 10 python3 -B full_fixture.py
fi
