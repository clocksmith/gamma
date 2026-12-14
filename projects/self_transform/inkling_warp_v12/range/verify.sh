#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh | cmp - LOCK.sha256
shasum -a 256 -c LOCK.sha256 >/dev/null
python3 -B product.py |cmp - product.json
python3 -B audit_range.py |cmp - verdict.json
if test "${WITH_TENSORS:-0}" = 1;then bash run.sh --stress |cmp - trials.json;fi
echo "Checked the range inequalities, three BF16 grids, largest adversarial displacements and 66 projection transactions."
