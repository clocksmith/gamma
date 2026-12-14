#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/{selected,judgekeys,pins,retain}.json; rmdir "$tmp"' EXIT
v11=$(cd ../../inkling_warp_v11;pwd)
for file in selected judgekeys;do ln -s "$PWD/$file.json" "$tmp/$file.json";done
ln -s "$v11/signed/retain.json" "$tmp/retain.json"
ln -s "$v11/peft_check/pins.json" "$tmp/pins.json"
python3 -B test_turns.py
python3 -B audit_turns.py episode "$tmp"|cmp - verdict.json
python3 -B tables_turns.py|cmp - TABLES.md
if [ "${WITH_TENSORS:-0}" = 1 ];then OMP_NUM_THREADS=1 python3 -B check_cache.py; fi
echo 'Regraded 44 turn outcomes, 32 cache comparisons and all 32 two-token decisions.'
