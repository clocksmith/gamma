#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../binding:.. PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B make.py |cmp - data.json
python3 -B certify.py |cmp - geometry.json
python3 -B test_permit.py
python3 -B count.py |PYTHONPATH=../duel python3 -B ../duel/replay_score.py verdict.json
python3 -B tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B permit.py text |PYTHONPATH=../duel python3 -B -c '
from pathlib import Path
import json,sys
for x,y in zip(sys.stdin,Path("text.jsonl").read_text().splitlines(),strict=True):
    x,y=map(json.loads,(x,y))
    assert abs(x.pop("margin")-y.pop("margin"))<=1.e-9 and x==y'
fi
