#!/bin/bash
# Offline replay from the exact Git tree whose files are in the v2 receipt.
set -euo pipefail
pin=9d3f243c991a66965c753a658f3c92722e94f3ec
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git -C ../../.. archive "$pin" projects/self_transform/{inkling_cpu_v1,inkling_warp_v1,inkling_warp_v2} | tar xf - -C "$tmp"
ref="$tmp/projects/self_transform"
for item in inkling_warp_v1/fresh/{score.py,choices.json} inkling_warp_v1/first/{strict-range-string,tensor-byte-range}/train.jsonl inkling_warp_v2/{fresh/cases.json,fresh/predictions.jsonl,fresh/prompts.jsonl,inverse.jsonl,inverse.mjs,lattice.mjs,diagnostic.json}; do
  cmp "../$item" "$ref/$item"
done
(cd "$ref/inkling_warp_v2" && bash verify.sh)
