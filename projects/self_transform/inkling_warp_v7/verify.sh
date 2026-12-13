#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash verify-dev.sh
python3 gate.py d1.jsonl deadline.json | cmp - deadline.txt
python3 extract.py deadline.json d1.jsonl | cmp - fit.json
cat ../inkling_warp_v6/{header.inc,run.inc} setup.inc edit.inc ../inkling_warp_v6/smoke.inc | cmp - run.mjs
cat ../inkling_warp_v6/{header.inc,run.inc} setup.inc alternatives.inc ../inkling_warp_v6/smoke.inc | cmp - controls.mjs
for file in *.mjs; do node --check "$file"; done
python3 report.py deadline.json d1.jsonl e1.jsonl | cmp - summary.json
python3 corruption.py
python3 compact.py | cmp - compact.json
python3 - <<'PY'
from pathlib import Path
import json,subprocess,sys,math
def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:compare(a[k],b[k])
    elif isinstance(a,float):assert math.isclose(a,b,abs_tol=1e-9)
    else:assert a==b
for name,args in [('controls.json',[]),('decision-check.json',['summary.json'])]:
    compare(json.loads(Path(name).read_text()),json.loads(subprocess.check_output([sys.executable,'diagnostics.py',*args])))
PY
python3 check_receipts.py e1.jsonl alt*.jsonl
node replay_packets.mjs e1.jsonl alt*.jsonl
python3 control_score.py alt*.jsonl | cmp - alternatives.json
python3 tables.py | cmp - TABLES.md
python3 contrasts.py | cmp - contrasts.json
python3 -B v7judge.py . | cmp - independent.json
sed "s/read('run.mjs')/read('cache-run.mjs')/" ../inkling_warp_v6/header.inc |
  cat - ../inkling_warp_v6/run.inc setup.inc cache.inc ../inkling_warp_v6/smoke.inc | cmp - cache-run.mjs
test "$(wc -c <curve.mjs |tr -d ' ')" -eq 1900
test "$(wc -c <lift.wgsl |tr -d ' ')" -eq 1703
test "$(wc -c <gpu.mjs |tr -d ' ')" -eq 1546
python3 cache_score.py k1.jsonl | cmp - cache.json
