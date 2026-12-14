#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c DOMAIN.sha256
python3 -B audit_words.py|cmp - ELIGIBLE.md
python3 -B - <<'PY'
import json
from pathlib import Path
def r(f):return json.loads(Path(f+".json").read_bytes())
p=r("rechecked")
q=r("domain")
if p!={"membership":True,"energy":True,"sites":[11,17,23],"start":q["sha"]}:raise ValueError("recheck")
if q["manifest"]!=r("../../inkling_cpu_v1/receipt/verified")["sha"]:raise ValueError("base")
PY
if test "$#" -eq 1;then
    export PYTHONPATH="$PWD/../lifts"
    export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
    python3 -B words12.py files "$1/manifest.json"|cmp - domain.json
    python3 -B handoff.py --send "$1"|python3 -B handoff.py --recheck|cmp - rechecked.json
fi
echo 'Reconstructed the three-site pairing table. Pass a local checkpoint directory to replay the weight checks.'
