#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B audit_stream.py|cmp - verdict.json
python3 -B tables_stream.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    source setup.sh
    nice -n 10 python3 -B test_stream.py
fi
