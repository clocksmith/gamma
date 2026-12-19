#!/bin/bash
# Add the thinking, deeper-pass and pass-count files to a worker copy made by stage.sh.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
out=$1
test -e "$out/WORKER.sha256"
cp "$here"/{think.py,think.sh,THINK.sha256,deeper.py,deeper.sh,DEEPER.sha256,passes.py,passes.sh,PASSES.sha256} "$out"
cp "$here"/../inkling_warp_v12/turns/{incremental.py,read_cases.py} "$out"
(cd "$out" && shasum -a 256 -c -s THINK.sha256 && shasum -a 256 -c -s DEEPER.sha256 && shasum -a 256 -c -s PASSES.sha256)
