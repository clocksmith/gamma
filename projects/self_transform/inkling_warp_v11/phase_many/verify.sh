#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B check_added.py|cmp - verdict.json
python3 -B tables_many.py|cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    source setup.sh
    nice -n 10 python3 -B test_shapes.py
fi
