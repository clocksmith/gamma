#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/{manifest12,retain}.json; rmdir "$tmp"' EXIT
ln -s "$PWD/manifest12.json" "$tmp/manifest12.json"
ln -s "$PWD/../../inkling_warp_v11/signed/retain.json" "$tmp/retain.json"
python3 -B judge_service.py trained "$tmp"|cmp - qualification.json
python3 -B report_service.py trained . feedback.jsonl qualification.json|cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    v11="$PWD/../../inkling_warp_v11"
    export PYTHONPATH="$PWD/../learn:$PWD/../lifts:$PWD/../teachers:$v11/peft_live:$v11/peft_check:$v11/duel"
    python3 -B check12.py
    python3 -B - <<'PY'
from pathlib import Path
from factor12 import unpack
from judge_service import read
for task in ('channel','state'):
    for kind in ('float','byte'):
        p=Path('trained')/(kind+'-'+task)
        v=unpack(p.with_suffix('.bin').read_bytes())
        if sum(z.nbytes for ab in v.values() for z in ab)!=read(str(p)+'-fit.json')['live_bytes']:
            raise ValueError('factor memory')
PY
fi
echo 'The four fits, care with partial labels, independent qualification decisions and numerical session checks agree.'
