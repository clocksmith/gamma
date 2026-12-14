#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
python3 -B recheck.py |cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    prev=../../inkling_warp_v11
    export PYTHONPATH=../lifts:../learn:../response:$prev/peft_live:$prev/peft_check:$prev/duel
    tmp=$(mktemp -d)
    trap 'rm -f "$tmp"/gqa.so; rmdir "$tmp"' EXIT
    export LIFT=$tmp/gqa.so
    cc -O3 -std=c11 -Wall -Wextra -Werror -fPIC -shared -I../lifts gqa_pair.c -o "$LIFT"
    nice -n 15 python3 -B test_group.py
    nice -n 15 python3 -B test_compact.py
    nice -n 15 python3 -B - <<'PY'
import real_sites,json,group_ops as op
d=json.load(open('real_sites.json'))
for i,part in enumerate(d['schedule']):
    for j,k in enumerate('ABC'):
        assert part['packets'][k]==op.sha(real_sites.make(i*3+j,i^(j%2))[0]).hex()
assert all(q['packet']==op.sha(real_sites.make(0,q['axis'],q['mode'])[0]).hex() for q in d['proof'])
print('Verified generated packet digests')
PY
fi
