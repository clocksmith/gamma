set -eu
cat ../inkling_warp_v6/{header.inc,run.inc} setup.inc edit.inc ../inkling_warp_v6/smoke.inc >run.mjs
node --check run.mjs
grep -E '  (chat-models|node_modules)' ../inkling_warp_v6/run.sha256 >run.sha256
cat ../inkling_warp_v6/runtime-extra.sha256 >>run.sha256
shasum -a 256 run.sh run.mjs deadline.json >>run.sha256
if test -f fit.json; then
  shasum -a 256 fit.json sin.bin select.mjs curve.mjs lift.wgsl gpu.mjs >>run.sha256
fi
