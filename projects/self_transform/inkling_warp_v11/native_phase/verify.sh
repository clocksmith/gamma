#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
(cd ../radius && shasum -a 256 -c RECEIPT.sha256 >/dev/null)
python3 -B grade.py measured|cmp - verdict.json
python3 -B locality.py |cmp - locality.json
python3 -B native_tables.py |cmp - TABLES.md
if [[ "${WITH_TENSORS:-0}" == 1 ]];then
    source setup.sh
    nice -n 10 python3 -B test_native.py
fi
