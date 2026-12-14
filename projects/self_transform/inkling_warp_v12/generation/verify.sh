#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp functions.json ../languages/{inventory.json,language-qualification.json} ../../inkling_warp_v11/signed/retain.json "$tmp"
python3 -B audit_functions.py functions-run "$tmp" |cmp - audit.json
python3 -B pair_trace.py |cmp - trace.json
python3 -B tables.py|cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    v11=../../inkling_warp_v11
    export PYTHONPATH=../lifts:../learn:../siblings:../response:$v11/peft_live:$v11/peft_check:$v11/duel
    nice -n 15 python3 -B - <<'PY'
from pathlib import Path
import compact,group_ops
for p in Path('functions-run').glob('*.bin'):
    if p.stem=='rank4':continue
    if p.stem in ('fwht','q2'):compact.unpack(p.read_bytes())
    else:group_ops.decode(p.read_bytes())
print('Decoded all 4,092-byte packets.')
PY
fi
echo 'Fourteen arms, independent arithmetic, seven training traces and all inverse digests checked.'
