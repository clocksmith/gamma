#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh | cmp - LOCK.sha256
bash check_proof.sh
export PYTHONDONTWRITEBYTECODE=1
if [[ "x${WITH_TENSORS:-0}" == x1 ]];then
  source setup.sh
  nice -n 10 python3 -B test_graph.py
  nice -n 10 python3 -B audit_graph.py --fit
else
  nice -n 10 python3 -B audit_graph.py
fi
python3 -B tables_graph.py|cmp - TABLES.md
