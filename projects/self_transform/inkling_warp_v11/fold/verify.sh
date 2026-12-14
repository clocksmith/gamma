#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PROBE.sha256
shasum -a 256 -c PLAN.sha256
python3 bound.py initial.json
python3 gram.py |cmp - certificate.json
python3 - <<'PY'
import json
from pathlib import Path
x,y=[json.loads(Path(q+'.json').read_text()) for q in ('initial','independent')]
assert y['verified'] and y['gram_entries']==4096 and y['words']==147456
assert y['initial']==y['inverse']==x['initial']
assert y['active']==x['active']['sha']
assert all(x['exact'][k]==y[k] for k in ['base_num','deviation_num'])
PY
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    python3 -m unittest test_fold test_gram test_independent
fi
