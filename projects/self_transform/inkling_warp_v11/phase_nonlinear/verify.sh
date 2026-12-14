#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../phase_rate
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PROOF.sha256
nice -n 10 python3 -B bound.py |cmp - bounds.json
nice -n 10 python3 -B cross.py bounds.json |cmp - cross.txt
