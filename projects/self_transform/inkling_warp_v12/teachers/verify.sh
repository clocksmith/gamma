#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/{panel12,pins,results,retain}.json; rmdir "$tmp"' EXIT
v11=$(cd ../../inkling_warp_v11;pwd)
ln -s "$PWD/panel12.json" "$tmp/panel12.json"
ln -s "$v11/signed/retain.json" "$tmp/retain.json"
for file in pins results;do ln -s "$v11/peft_check/$file.json" "$tmp/$file.json";done
python3 -B test12.py
python3 -B judge12.py observed "$tmp"|cmp - verdict.json
python3 -B tables12.py|cmp - TABLES.md
echo 'Recomputed both admission tests and matched all five arms to their published pins and progress logs.'
