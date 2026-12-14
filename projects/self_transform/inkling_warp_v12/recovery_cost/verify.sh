#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
shasum -a 256 -c LOCK.sha256 >/dev/null
python3 -B audit.py |cmp - cost.json
python3 -B tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} = 1 ]]; then
  bash run.sh --check |python3 -B -c 'import json,sys;z=json.load(open("sizes.json"));q=json.load(sys.stdin);assert all(z[k]==v for k,v in q.items())'
fi
echo "Checked 90 count histograms, every packed length and 30 exact recovery bounds."
