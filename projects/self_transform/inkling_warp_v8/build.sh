#!/bin/bash
set -euo pipefail
name=${1:-smoke}
sed "s/read('run.mjs')/read('${name}.mjs')/" ../inkling_warp_v6/header.inc > "$name.mjs"
cat ../inkling_warp_v6/run.inc >>"$name.mjs"
sed "s/deadline.json/cases.json/" ../inkling_warp_v7/setup.inc >>"$name.mjs"
if [ "$name" = smoke ]; then
  cat runtime.inc >>"$name.mjs"
else
  sed '/^ const init=tick();/,$d' runtime.inc >>"$name.mjs"
  cat capture.inc >>"$name.mjs"
  sed -n '/^ const init=tick();/,$p' runtime.inc >>"$name.mjs"
fi
if [ "$name" != smoke ]; then cat study.inc >>"$name.mjs"; fi
cat ../inkling_warp_v6/smoke.inc >>"$name.mjs"
sed "s/run.mjs/$name.mjs/g;s/run.sha256/$name.sha256/g;s/iw7-/iw8-/g;s/15m/24m/" ../inkling_warp_v7/run.sh >"$name.sh"
grep -v 'loop-layer-executor' runtime.sha256 >"$name.sha256"
cat patch.sha256 >>"$name.sha256"
shasum -a 256 "$name.sh" "$name.mjs" cases.json raw1.jsonl fit.mjs lift.mjs device.mjs matmul.wgsl lift.wgsl sin.bin >>"$name.sha256"
node --check "$name.mjs"
