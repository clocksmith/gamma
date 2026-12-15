#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
shasum -a 256 -c PLAN.sha256 >/dev/null
shasum -a 256 -c LOCK.sha256 >/dev/null
bash ../call_gradients/verify.sh
python3 -B test_audit.py
python3 -B audit_sites.py ../slot_calls/slot-ranks |cmp - verdict.json
python3 -B tables.py |cmp - TABLES.md
echo 'Per-visit counts, all singular values and the 360 matrix summaries checked.'
