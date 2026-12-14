#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
shasum -a 256 -c LOCK.sha256 >/dev/null
python3 -B audit.py|cmp - audit.json
python3 -B table.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]]; then
  bash run.sh --fixture|python3 -B -c 'import json,sys;q=json.load(sys.stdin);assert q["synthetic"] and q["spot"]==11059200'
fi
echo 'Checked 192 direct hashes, 12 complete trajectories and 10 returns per trajectory.'
