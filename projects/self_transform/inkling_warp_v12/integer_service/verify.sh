#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
for f in DOT RUNTIME OFFLINE;do shasum -a 256 -c "$f.sha256" >/dev/null;done
export PYTHONPATH=$PWD:$PWD/../two_byte:$PWD/../slot_calls:$PWD/../speech_tasks:$PWD/../generation:$PWD/../integer_bridge:$PWD/../narrow_merge:$PWD/../narrow_cpu
export PYTHONPATH=$PYTHONPATH:$PWD/../turns:$PWD/../teachers:$PWD/../languages
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B check_read.py mac
if [[ -f amd-products.json ]];then python3 -B check_read.py amd;fi
python3 -B check_targets.py fixture.json
python3 -B test_audit.py
if [[ -f expected.json ]];then python3 -B check_targets.py expected.json;fi
if [[ -f ADMIT.sha256 ]];then shasum -a 256 -c ADMIT.sha256 >/dev/null;fi
if [[ -f audit.json ]];then python3 -B audit_grid.py | cmp - audit.json;fi
if [[ "${WITH_TENSORS:-0}" = 1 ]];then
    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT
    export DOT_GRID=$work/dot.so
    sh build.sh
    python3 -B test_multiply.py --stress >"$work/stress.json"
    python3 -B test_judge.py
fi
