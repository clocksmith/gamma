#!/bin/bash
# Create a new restricted worker copy. Inputs and the later selection are staged separately.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
out=$1
mkdir "$out"
cp "$here"/{common.py,inkling.py,peer.py,worker.sh,WORKER.sha256} "$out"
cp "$here"/../inkling_cpu_v1/{cpu.py,check.mjs} "$here"/../inkling_warp_v9/fast.c "$out"
(cd "$out" && shasum -a 256 -c -s WORKER.sha256)
