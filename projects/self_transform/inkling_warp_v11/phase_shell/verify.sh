#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
source setup.sh
nice -n 10 python3 -B test_shell.py
nice -n 10 python3 -B audit.py |cmp - bounds.json
python3 -B tables.py|cmp - TABLES.md
if [[ -n "${MODEL:-}" && "${REPLAY_SOURCE:-0}" == 1 ]];then
    nice -n 10 python3 -B measure.py | python3 -B compare.py
fi
