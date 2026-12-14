#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
(cd ../radius && shasum -a 256 -c RECEIPT.sha256 >/dev/null)
python3 -B fc_judge.py measured|cmp - verdict.json
python3 -B fc_tables.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    source setup.sh
    python3 -B test_cells.py
fi
