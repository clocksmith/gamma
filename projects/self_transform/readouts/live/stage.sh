#!/bin/bash
# Run from the checkout, then copy only readout.npy from the teaching run on the CPU host.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
out=$1
mkdir "$out"
cp "$here"/{serve.py,route.py,run.sh,LIVE.sha256} "$out"
cp "$here"/../{CASES.json,inkling.py,common.py,policy.py,peer.py} "$out"
cp "$here"/../../inkling_cpu_v1/{cpu.py,check.mjs} "$here"/../../inkling_warp_v9/fast.c "$out"
cp "$here"/../evidence/{test.jsonl,model.json,lenses.json} "$out"
(cd "$out" && shasum -a 256 -c -s LIVE.sha256 && shasum -a 256 test.jsonl model.json lenses.json >FROZEN.sha256)
