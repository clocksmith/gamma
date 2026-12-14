#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../fold OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PLAN.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B judge_lanes.py . ../bithead/runs ../route/runs |cmp - verdict.json
python3 -B tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -B - <<'PY'
import tempfile,subprocess,os
with tempfile.TemporaryDirectory() as d:
    p=d+'/rows.so'
    subprocess.run('cc -O3 -Wall -Wextra -Werror -std=c11 -shared -fPIC rows.c -o'.split()+[p],check=True)
    subprocess.run(['python3','-B','test_rows.py'],check=True,env=dict(os.environ,LIB=p))
PY
fi
