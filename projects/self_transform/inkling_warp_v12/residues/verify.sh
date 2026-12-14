#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh | cmp - LOCK.sha256
python3 -B enumerate_codes.py | cmp - codes.json
python3 -B audit_codes.py | cmp - outcome.json
python3 -B audit_codes.py --table | cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1; then bash run.sh --test;fi
echo "All four coverage counts, six numerical targets, twenty chained and 64 single-install/undo transitions verified."
