#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c LOCK.sha256
shasum -a 256 -c PLAN.sha256
python3 -B test_domain.py
python3 -B domain_check.py |cmp - verdict.json
python3 -B tables.py|cmp - TABLES.md
if test -n "${DOMAINS:-}";then
   python3 -B domain_check.py "$DOMAINS"|cmp - mapping.json
fi
