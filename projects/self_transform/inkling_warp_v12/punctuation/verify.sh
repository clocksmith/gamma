#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh |cmp - LOCK.sha256
python3 -B judge_cue.py cue-run ../generation/functions-run images.json |cmp - cue-score.json
python3 -B ledger.py
python3 -B tables.py |cmp - TABLES.md
if test "${WITH_MODEL:-0}" = 1; then
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    export LIFT="$tmp/libgqa12.so"
    cc -std=c11 -O3 -fPIC -shared -I../lifts ../siblings/gqa_pair.c -o "$LIFT"
    v11=../../inkling_warp_v11
    export PYTHONPATH=../turns:../lifts:../learn:../siblings:../response:$v11/peft_live:$v11/peft_check:$v11/duel
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    python3 -B ../response/handoff.py --send "$MODEL" |nice -n 15 python3 -B test_intervene.py ../response/domain.json ../generation/functions-run ../generation/geometry.json |cmp - images.json
fi
echo 'Verified the counterfactual punctuation measurements.'
