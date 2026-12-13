#!/bin/bash
set -euo pipefail
python3 bundle.py
sed -e "s/read('smoke.mjs')/read('fused.mjs')/" -e '/^ log({type:.*done.*end:check/,$d' smoke.mjs >fused.mjs
cat fused.inc ../inkling_warp_v6/smoke.inc >>fused.mjs
sed 's/smoke/fused/g' smoke.sh >fused.sh
grep -v '  smoke[.]' smoke.sha256 >fused.sha256
shasum -a 256 bundled.mjs bundle.wgsl fused.sh fused.mjs >>fused.sha256
node --check fused.mjs
