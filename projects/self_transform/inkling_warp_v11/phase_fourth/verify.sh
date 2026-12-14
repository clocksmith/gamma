#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B check.py
if [[ -n "${MODEL:-}" && "${REPLAY_SOURCE:-0}" == 1 ]];then
    source setup.sh
    nice -n 10 python3 -B qualify.py | python3 -B match_replay.py
fi
