#!/bin/bash
# Inference takes only the frozen code, the fitted readout and the unlabelled requests.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
dest=$1
mkdir "$dest"
cp "$here"/{bound.py,panel.py,compare.py,physical.py,worker.sh,CASES.json,WORKER.sha256} "$dest"
cp "$here"/../readouts/{common.py,inkling.py,policy.py,peer.py} "$dest"
cp "$here"/../readouts/live/{serve.py,route.py} "$dest"
cp "$here"/../readouts/evidence/{model.json,lenses.json} "$dest"
cp "$here"/../inkling_cpu_v1/{cpu.py,check.mjs} "$dest"
cp "$here"/../inkling_warp_v9/fast.c "$dest"
(cd "$dest" && shasum -a 256 -c -s WORKER.sha256)
