#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
base=$PWD
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$base:$base/../duel:$base/.."
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
(cd ../duel && bash lock.sh |cmp - LOCK.sha256 && shasum -a 256 -c RECEIPT.sha256)
python3 -m unittest test_signed test_table_signed
python3 - <<'PY'
from pathlib import Path
import tempfile,os
from check_integer import collect,raw
from replay_score import same
src=Path.cwd()
with tempfile.TemporaryDirectory() as folder:
    dest=Path(folder)
    (dest/'panels.json').symlink_to(src/'../duel/panels.json')
    (dest/'retain.json').symlink_to(src/'retain.json')
    os.chdir(dest)
    observed=collect(src/'runs',dest,src/'../duel')
    # The stack records a tuple of digest lists. JSON serializes this pair as a list.
    observed['stack']['start']=list(observed['stack']['start'])
    print('Rechecked execution',same(observed,raw(src/'ledger.json')))
    for name in ('predictions.jsonl','retention.jsonl'):
        assert (src/name).read_bytes()==(dest/name).read_bytes()
PY
python3 score_signed.py ../duel/manifest.json ../duel/fits.jsonl ../duel/results.jsonl predictions.jsonl retention.jsonl | python3 ../duel/replay_score.py verdict.json
python3 table_signed.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
    python3 -m unittest test_lattice test_direct
    python3 fixture.py |cmp - fixture.json
    python3 smoke.py
fi
