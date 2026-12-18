#!/bin/bash
# Use distinct fresh directories for the two processes.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
out=$1
phase=$2
[[ "$phase" == live || "$phase" == cold ]]
mkdir "$out"
cp "$here"/{protocol.py,session.py,run.py,worker.sh,WORKER.sha256} "$out"
cp "$here"/../readouts/common.py "$out"
cp "$here"/../inkling_cpu_v1/{cpu.py,check.mjs} "$out"
cp "$here"/../inkling_warp_v9/fast.c "$out"
mkdir "$out/$phase"
cp "$here/evidence/$phase"/{INPUTS.sha256,jobs.json,work.json} "$out/$phase/"
if [[ "$phase" == cold ]]; then
  cp "$here/evidence/$phase/answers.json" "$out/$phase/"
fi
(cd "$out" && shasum -a 256 -s -c WORKER.sha256 && shasum -a 256 -s -c "$phase/INPUTS.sha256")
