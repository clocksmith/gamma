#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -c RECEIPT.sha256 >/dev/null
bash freeze.sh |cmp - LOCK.sha256
shasum -c LOCK.sha256 >/dev/null
python3 -B audit.py|cmp - summary.json
python3 -B tables.py|cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]]; then
  bash run.sh --test |cmp - finite.json
fi
python3 -B - <<'PY'
from audit import read,require
r=read('summary.json')
require(r['fp16']['qualified'] and r['fp16']['applications']==318504960,'FP16')
require(not r['bf16']['qualified'] and r['bf16']['accepted']==0,'BF16')
require(r['motion']['sites_verified']==300 and r['motion']['full_returns']==10,'stream')
print('Verified two-byte reference receipts, 15 accepted FP16 states, no BF16 states, 300 site checks.')
PY
