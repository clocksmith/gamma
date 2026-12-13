#!/bin/bash
# Run from this directory in a checkout containing the adjacent v1 and v2 studies.
set -euo pipefail
shasum -a 256 -c RECEIPT.sha256
head -10 RUN.sha256 | shasum -a 256 -c -
bash pin.sh | cmp - RUN.sha256
node --check qualify.mjs
node test.mjs
node check-packets.mjs
python3 -B check-log.py
python3 -B audit.py | cmp - summary.json
python3 -B -m unittest -q test_audit
