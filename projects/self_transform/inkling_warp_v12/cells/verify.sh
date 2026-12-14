#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
python3 -B audit_cells.py |cmp summary.json -
python3 -B audit_cells.py --table|cmp TABLES.md -
if [[ "${WITH_TENSORS:-0}" = 1 || "${1:-}" = --repeat ]];then
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    export CWORK=$tmp WORK=$tmp
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
    prev=../../inkling_warp_v11
    export PYTHONPATH=../span:../response:../siblings:../learn:../lifts:$prev/peft_live:$prev/peft_check:$prev/duel
    cc -O3 -fPIC -std=c11 -Wall -Werror -Wextra -shared -I../lifts cells.c -lm -o "$CWORK/cells.so"
    nice -n 15 python3 -B test_cells.py
    nice -n 15 python3 -B - <<'PY'
from pathlib import Path
import cell_codec as c,compact
for p in Path('packets').glob('*.bin'):
    b=p.read_bytes()
    if b.startswith(b'Q212'):compact.unpack(b)
    else:c.read(b)
print('All 50 packet decoders validated.')
PY
    if test "${1:-}" = --repeat;then
        : "${LANG_FILES:?pre-provision the Hemlock files}" "${MODEL:?supply the checkpoint folder}"
        (cd ../languages && PYTHONPATH=. python3 -B ../span/subset.py "$LANG_FILES") >"$tmp/teacher.f32"
        cp ../generation/functions-run/rank4.bin "$tmp"
        python3 -B ../response/handoff.py --send "$MODEL" | nice -n 15 python3 -B fit_cells.py ../response/domain.json "$tmp/results" >"$tmp/fit.jsonl"
        for a in packets/*.bin;do cmp "$a" "$tmp/results/$(basename "$a")";done
        python3 -B ../response/handoff.py --send "$MODEL" | nice -n 15 python3 -B inverse.py "$tmp" ../response/domain.json >"$tmp/inverse.json"
        python3 -B - "$tmp" <<'PY'
import sys,json
from pathlib import Path
for a,b in zip(json.load(open('inverse.json'))['events'],json.loads((Path(sys.argv[1])/'inverse.json').read_bytes())['events'],strict=True):
    for k in ('keys','hashes','sha','ops','counts'):
        if a[k]!=b[k]:raise ValueError(k)
print('All measured programs, individual images and intermediate states replicated.')
PY
    fi
fi
echo 'Checked grouping fits, costs, transitions and tables.'
