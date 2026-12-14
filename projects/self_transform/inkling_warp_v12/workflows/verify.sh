#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh|cmp - LOCK.sha256
export PYTHONPATH=../generation:../languages:../turns:../teachers:../service
d=$(mktemp -d)
trap 'for fn in policies.json symbolic.json language-qualification.json retain.json;do unlink "$d/$fn";done;rmdir "$d"' EXIT
cp policies.json symbolic.json ../languages/language-qualification.json ../../inkling_warp_v11/signed/retain.json "$d"
python3 -B policy_audit.py policies-run "$d"|cmp - policies-verdict.json
python3 -B partitions.py policies-run|cmp - behavior.json
python3 -B tables.py|cmp - TABLES.md
python3 -B policy_rules.py|cmp - symbolic.json
python3 -B test_policy.py
echo "Verified 15 generation arms, two solo training budgets, full product, independent branch signatures and model return."
