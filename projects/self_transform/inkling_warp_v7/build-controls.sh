#!/bin/bash
set -eu
cat ../inkling_warp_v6/{header.inc,run.inc} setup.inc alternatives.inc ../inkling_warp_v6/smoke.inc >controls.mjs
node --check controls.mjs
sed -e 's/run.mjs/controls.mjs/g' -e 's/run.sha256/controls.sha256/g' run.sh >controls.sh
grep -vE '  run.(mjs|sh)$' run.sha256 >controls.sha256
shasum -a 256 controls.sh controls.mjs alternatives.mjs activate.wgsl >>controls.sha256
