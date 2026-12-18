#!/bin/bash
set -euo pipefail
umask 077
base=$(cd "$(dirname "$0")" && pwd)
out=$1
mkdir "$out"
cp "$base"/{lessons.py,context.py,make_reader.py,probe.py,worker.sh,WORKER.sha256} "$out"
cp "$base"/../readouts/{common.py,policy.py} "$out"
cp "$base"/../inkling_cpu_v1/{cpu.py,check.mjs} "$out"
cp "$base"/../inkling_warp_v9/fast.c "$out"
(cd "$out" && shasum -a 256 -s -c WORKER.sha256)
