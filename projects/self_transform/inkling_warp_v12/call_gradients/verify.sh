#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
shasum -a 256 -c LOCK.sha256 >/dev/null
(cd ../slot_calls;shasum -a 256 -c FROZEN_FITS.sha256 >/dev/null)
python3 -B audit_roles.py ../slot_calls/slot-ranks |cmp - verdict.json
python3 -B - <<'PY'
import hashlib,json
from pathlib import Path
first=Path('first-attempt.jsonl').read_bytes()
assert hashlib.sha256(first).hexdigest()=='7c3fe05df0c2e53f6a82cd61e1e68041e9294ab24d33c2c99d4ae69ab5517dfb'
def base(data):
    return [row for row in map(json.loads,data.splitlines())
            if row['event']=='attribution' and row['arm']=='base']
before,after=base(first),base(Path('trace.jsonl').read_bytes())
assert len(before)==32 and sum(row['positions'] for row in before)==3611
for i,(a,b) in enumerate(zip(before,after,strict=True)):
    assert a['step']==i and all(a[k]==b[k] for k in ('step','positions','hits','loss'))
print('First attempt repeated exactly on 32 base batches. Its additional batch time was %.3f s.' %
      sum(row['seconds'] for row in before))
PY
python3 -B tables.py |cmp - TABLES.md
echo 'Token roles, loss, attribution, ranks and frozen fits checked.'
