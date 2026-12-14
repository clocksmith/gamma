#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh |cmp - LOCK.sha256
shasum -a 256 -c LOCK.sha256 >/dev/null
shasum -a 256 -c CONTROLS.sha256 >/dev/null
python3 -B audit_carry.py |cmp - verdict.json
python3 -B audit_carry.py --table |cmp - TABLES.md
python3 -B stronger.py |cmp - DIRECT.md
if test "${WITH_TENSORS:-0}" = 1;then
    bash run.sh --scalar |cmp - scalar.json
    bash run.sh --stress |cmp - stress.json
fi
echo "Checked tag audit, state paths and both numerical comparisons."
