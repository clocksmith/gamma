#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
if test "${WITH_TENSORS:-0}" = 1;then
    work=$(mktemp -d)
    trap 'rm -f "$work"/{pair.so,checks.json};rmdir "$work"' EXIT
    export PYTHONPATH=../lifts:../../inkling_warp_v11/peft_live:../../inkling_warp_v11/peft_check
    export LIFT="$work/pair.so"
    cc -std=c11 -O3 -Wall -Werror -fPIC -shared ../lifts/pair.c -o "$LIFT"
    nice -n 10 python3 -B test_train.py
    nice -n 10 python3 -B check_derivative.py >"$work/checks.json"
    python3 -B - "$work/checks.json" <<'PY'
import json,sys
x,y=[json.load(open(p)) for p in ('checks.json',sys.argv[1])]
assert len(x['rows'])==len(y['rows'])==60
for a,b in zip(x['rows'],y['rows']):
    for k in ('axis','mode','layout','rows','skipped','changed','site'):assert a[k]==b[k]
    for r in (a,b):
        assert r['normalized']==abs(r['derivative']-r['difference'])/max(1,abs(r['derivative']))<1e-5
print('Generated forward, membership and continuous gradient checks agree.')
PY
fi
