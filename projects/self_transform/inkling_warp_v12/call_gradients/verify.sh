#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
shasum -a 256 -c LOCK.sha256 >/dev/null
(cd ../slot_calls;shasum -a 256 -c FROZEN_FITS.sha256 >/dev/null)
python3 -B audit_roles.py ../slot_calls/slot-ranks |cmp - verdict.json
python3 -B tables.py |cmp - TABLES.md
echo 'Token roles, loss, attribution, ranks and frozen fits checked.'
