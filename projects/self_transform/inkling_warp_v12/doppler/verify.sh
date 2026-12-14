#!/bin/bash
set -euo pipefail
shopt -s dotglob
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B audit_device.py |cmp - verdict.json
if [ "${WITH_TENSORS:-0}" = 1 ];then
    d=$(mktemp -d)
    trap 'rm -f "$d"/{clean,overflow,nan}/*.bin "$d"/{ops.so,expected.json,cycle.inc,pair12.wgsl,merkle_sha256.wgsl}; rmdir "$d"/{clean,overflow,nan} "$d"' EXIT
    export LIFT="$d/ops.so" PYTHONPATH="$PWD/../lifts"
    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
    cc -O3 -std=c11 -Wall -Wextra -Werror -shared -fPIC ../lifts/pair.c -o "$LIFT"
    nice -n 15 python3 -B generate12.py "$d" |cmp - expected.json
    cp expected.json ../lifts/cycle.inc pair12.wgsl ../../inkling_warp_v9/switch/merkle_sha256.wgsl "$d/"
    python3 -B - "$d" <<'PY'
import sys,json,hashlib
from pathlib import Path
for packet,digest in json.loads(Path("packet_pins.json").read_text()).items():
    paths=list(Path(sys.argv[1]).glob("*/"+packet+".bin"))
    if not paths or any(hashlib.sha256(p.read_bytes()).hexdigest()!=digest for p in paths):raise ValueError(packet)
PY
    testfile="$PWD/test_device.mjs"
    (cd "$d";nice -n 15 node "$testfile" host "$d") |cmp - <(head -1 events.jsonl)
fi
echo 'Verified framed digests, command order, refusal and per-site bytes. Re-executing WGSL requires the software device.'
