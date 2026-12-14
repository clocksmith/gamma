#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -c RECEIPT.sha256 >/dev/null
bash lock.sh | cmp - LOCK.sha256
shasum -c LOCK.sha256 >/dev/null
python3 -B audit_float.py | cmp - summary.json
python3 -B tables.py | cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} = 1 ]]; then
  bash run.sh --finite | cmp - finite.json
fi
python3 -B - <<'PY'
import json
s=json.load(open("summary.json"))
assert s['arithmetic_only'] and s['restored']==318504960 and s['raw']==4714604 and s['snap']==22
assert json.load(open('check.json'))==dict(reference='independent 48-row FP64 offsets',changed_destinations=s['snap'],digest_count=90)
print("All 15 state receipts agree. Independent cross-check recorded for 90 digests.")
PY
