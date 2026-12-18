#!/bin/bash
# Add the thinking arm's files to a worker copy made by stage.sh.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
out=$1
test -e "$out/WORKER.sha256"
cp "$here"/{think.py,think.sh,THINK.sha256} "$here"/../inkling_warp_v12/turns/{incremental.py,read_cases.py} "$out"
(cd "$out" && shasum -a 256 -c -s THINK.sha256)
