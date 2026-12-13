#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c sealed.sha256
shasum -a 256 -c predictions.sha256
python3 -m unittest -q test_score
python3 check_state.py
cat header.inc run.inc swap.inc study.inc smoke.inc | cmp - run.mjs
node --check run.mjs
python3 score.py examples.json gold.json answers.jsonl | cmp - score.json
python3 audit.py | cmp - audit.json
python3 reach.py | cmp - reach.json
python3 menu.py | cmp - menu.json
python3 disagreement.py | cmp - disagreement.json
python3 ceiling.py | cmp - ceiling.json
python3 tables.py | cmp - TABLES.md
python3 - <<'PY'
import json, numpy as np, tempfile, shutil, subprocess, sys
from pathlib import Path
with tempfile.TemporaryDirectory() as folder:
    p=Path(folder)
    for name in ['examples.json','support.json','base.jsonl','fit.py','assemble.py','run.mjs']:
        shutil.copy(name,p)
    subprocess.run([sys.executable,'fit.py'],cwd=p,check=True)
    assert (p/'plans.json').read_bytes()==Path('plans.json').read_bytes()
    def strip_times(row):
        return {k:strip_times(v) for k,v in row.items() if k!='ms'} if isinstance(row,dict) else row
    a,b=[strip_times(json.loads(q.read_text())) for q in (p/'trace.json',Path('trace.json'))]
    for i in a:
        for arm,r in a[i].items():
            for k,v in r.items():
                np.testing.assert_allclose(v,b[i][arm][k],rtol=1e-6,atol=1e-8)
    with np.load('adapters.npz') as ref, np.load(p/'adapters.npz') as got:
        for k in ref.files: np.testing.assert_allclose(got[k],ref[k],rtol=1e-5,atol=1e-7)
    for name in ['prompt.jsonl','check.jsonl']: shutil.copy(name,p)
    subprocess.run([sys.executable,'assemble.py'],cwd=p,check=True)
    for name in ['answers.jsonl','external.json']:
        assert (p/name).read_bytes()==Path(name).read_bytes()
print('Verified support-only refit, packet bytes, score, predictions and logged state checks')
PY
python3 -m unittest -q test_preflight
python3 support_only.py | python3 preflight.py | cmp - preflight.json
