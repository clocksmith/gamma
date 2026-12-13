set -eu
cat header.inc run.inc swap.inc study.inc smoke.inc >run.mjs
grep -E '  (node_modules|chat-models)' ../inkling_warp_v5/stream.sha256 >run.sha256
cat hook.sha256 >>run.sha256
shasum -a 256 run.sh run.mjs exchange.wgsl >>run.sha256
node --check run.mjs
