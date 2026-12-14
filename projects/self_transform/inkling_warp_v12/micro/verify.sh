#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh|cmp - LOCK.sha256
d=$(mktemp -d)
trap 'for f in "$d"/{functions.json,retain.json,core.so};do if test -f "$f";then unlink "$f";fi;done;rmdir "$d"' EXIT
cp ../generation/functions.json ../../inkling_warp_v11/signed/retain.json "$d"
export PYTHONPATH=../generation
python3 -B judge_micro.py micro-run "$d" ../generation/functions-run |cmp - micro-judgment.json
python3 -B summarize_micro.py|cmp - TABLES.md
python3 -B entry_tokens.py|cmp - ENTRY.md
if test "${WITH_TENSORS:-0}" = 1;then
    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    prev=../../inkling_warp_v11
    export PYTHONPATH=../generation:../lifts:../learn:../siblings:../response:$prev/peft_live:$prev/peft_check:$prev/duel
    export LIFT=$d/core.so
    cc -O3 -std=c11 -Wall -Wextra -Werror -fPIC -shared -I../lifts ../siblings/gqa_pair.c -o "$LIFT"
    nice -n 15 python3 -B test_micro.py|cmp - checks.json
fi
echo "All short packets, released answers, training trajectories and return checks reconciled."
