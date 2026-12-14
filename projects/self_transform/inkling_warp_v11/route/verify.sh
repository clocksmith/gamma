#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$(cd ../bithead && pwd):$(cd ../fold && pwd)"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh | cmp - LOCK.sha256
cmp initial.json ../fold/initial.json
python3 -B - <<'PYTHON'
import tempfile,shutil,subprocess,sys
with tempfile.TemporaryDirectory() as tmp:
    for name in ["../bithead/route_score.py","../bithead/test_routes.py","test_joint.py","joint_score.py"]:
        shutil.copy(name,tmp)
    subprocess.run([sys.executable,"-B","-m","unittest","test_joint"],cwd=tmp,check=True)
PYTHON
python3 -B audit_transfer.py . ../bithead |cmp - audit.json
python3 -B joint_score.py ../bithead/panel.json ../bithead/roster.json ../bithead/runs/predictions.jsonl runs/predictions.jsonl |cmp - verdict.json
python3 -B tables.py |cmp - TABLES.md
python3 -B reader.py |cmp - readout.html
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B -m unittest test_route
    python3 -B smoke_transfer.py
fi
