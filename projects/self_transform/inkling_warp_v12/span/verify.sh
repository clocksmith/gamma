#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
export WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
export PYTHONPATH=../lifts:../response PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
cc -std=c11 -O3 -Wall -Wextra -Werror -fPIC -I../lifts -shared cover.c -lm -o "$WORK/cover.so"
python3 -B test_span.py
python3 -B audit_span.py span.jsonl |cmp summary.json -
python3 -B audit_span.py span.jsonl --table|cmp TABLES.md -
if [[ "${1:-}" == --repeat ]];then
    : "${LANG_FILES:?pre-provision the Hemlock files}" "${MODEL:?supply the checkpoint folder}"
    (cd ../languages && PYTHONPATH=. python3 -B ../span/subset.py "$LANG_FILES") >"$WORK/teacher.f32"
    cp ../generation/functions-run/rank4.bin "$WORK"
    python3 -B ../response/handoff.py --send "$MODEL" | python3 -B span.py ../response/domain.json >"$WORK/replay"
    python3 -B audit_span.py "$WORK/replay" >"$WORK/checked"
    python3 -B - "$WORK/replay" <<'PY'
import json,sys,math
for s,t in zip(open(sys.argv[1]),open("span.jsonl"),strict=True):
    a,b=json.loads(s),json.loads(t)
    for k in ("seconds","ties_checked"):a.pop(k);b.pop(k)
    for k in ("energy","rounding"):
        if not math.isclose(a.pop(k),b.pop(k),rel_tol=1e-9,abs_tol=1e-7):raise ValueError(k)
    v,w=a.pop("options"),b.pop("options")
    if set(v)!=set(w) or any(not math.isclose(v[k],w[k],abs_tol=1e-10) for k in v):raise ValueError("floating reference")
    if a!=b:raise ValueError("integer receipt")
print("Repeated all 4608 measured optima including excluded positions.")
PY
fi
echo 'Exact search witnesses, 24 summaries and 34 exhaustive checks agree.'
