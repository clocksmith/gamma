#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh|cmp - LOCK.sha256
python3 -B audit.py|cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1; then bash run.sh|cmp - trials.json; fi
echo "Reconciled all guards, sign changes and noncommuting paths."
