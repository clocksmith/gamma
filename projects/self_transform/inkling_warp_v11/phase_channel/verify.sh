#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
export PYTHONDONTWRITEBYTECODE=1
python3 -B check_bound.py
python3 -B reference.py
python3 -B audit_channel.py |cmp - decision.json
python3 -B tables_channel.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]]; then
    source setup.sh
    nice -n 10 python3 -B test_turn.py
    nice -n 10 python3 -B audit_channel.py --retrain |cmp - decision.json
fi
