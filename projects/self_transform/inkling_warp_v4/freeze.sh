set -eu
study=$1
shift
shasum -a 256 "$@" "$study.mjs" run.sh lattice.mjs packet.mjs shader.mjs edit.wgsl supports.json diagnostic.json prompts.jsonl
tail -4 ../inkling_warp_v3/RUN.sha256
