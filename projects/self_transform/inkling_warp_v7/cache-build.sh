#!/bin/bash
set -euo pipefail
sed "s/read('run.mjs')/read('cache-run.mjs')/" ../inkling_warp_v6/header.inc > cache-run.mjs
cat ../inkling_warp_v6/run.inc setup.inc cache.inc ../inkling_warp_v6/smoke.inc >>cache-run.mjs
sed -e 's/run.mjs/cache-run.mjs/g' -e 's/run.sha256/cache-run.sha256/g' run.sh >cache-run.sh
grep -vE '  run[.](mjs|sh)$' run.sha256 >cache-run.sha256
shasum -a 256 cache-run.mjs cache-run.sh alternatives.mjs >>cache-run.sha256
node --check cache-run.mjs
