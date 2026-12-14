#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash shape_lock.sh|cmp - SHAPE.sha256
bash lock.sh|cmp - HYBRID.sha256
python3 -B judge_shape.py shape.jsonl |cmp - shape.json
python3 -B - <<'PY'
from pathlib import Path
import hashlib,json
p=Path('attempt-1')
def read(a):
    return {n:s for s,n in (x.split('  ') for x in Path(a).read_text().splitlines())}
assert (p/'status').read_text().strip()=='1'
assert 'deepStrictEqual' in (p/'error.txt').read_text()
f=read(p/'SHAPE.sha256')
assert f['worker.mjs']==hashlib.sha256((p/'worker.mjs').read_bytes()).hexdigest()
assert {k for k,v in read('SHAPE.sha256').items() if f[k]!=v}=={'worker.mjs'}
first=json.loads((p/'shape.jsonl').read_text().splitlines()[0])
del first['record']['seconds']
assert first==json.loads(Path('shape-pins.json').read_bytes())
PY
if [[ "${WITH_TENSORS:-0}" = 1 ]];then
    export STUDY=$(cd ../.. && pwd)
    dir=$(mktemp -d)
    trap 'rm -rf "$dir"' EXIT
    (
        cd "$dir"
        bash "$STUDY/inkling_warp_v12/hybrid/shape_stage.sh" >/dev/null
        python3 -B compose.py
        for n in worker.mjs program_gqa.mjs session.mjs;do node --check "$n";done
        export LIFT=$PWD/gs12.so
        cc -std=c11 -O3 -Wall -Wextra -Werror -shared -fPIC gqa_pair.c -o "$LIFT"
        export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
        nice -n 15 python3 -B gate_shape.py --host >fresh.json
        python3 -B - <<'PY'
from pathlib import Path
import json
digest=json.loads(Path('fresh.json').read_bytes())
del digest['record']['seconds']
assert digest==json.loads(Path('shape-pins.json').read_bytes())
PY
    )
fi
echo 'Shape test, rejection and original attempt verified.'
