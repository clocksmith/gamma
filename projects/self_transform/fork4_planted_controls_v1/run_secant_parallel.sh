#!/bin/bash
# Run secant units in parallel chunks: run_secant_parallel.sh CONFIG.json OUTDIR CHUNK JOBS
# Units are seed_start .. seed_start+units-1; parts are concatenated in seed order into OUTDIR/units.jsonl.
set -euo pipefail
cfg=$(realpath "$1"); out=$(realpath -m "$2"); chunk=$3; jobs=$4
here=$(dirname "$(realpath "$0")")
mkdir -p "$out"
start=$(python3 -c "import json;print(json.load(open('$cfg'))['seed_start'])")
units=$(python3 -c "import json;print(json.load(open('$cfg'))['units'])")
end=$((start + units))
seq "$start" "$chunk" $((end - 1)) | xargs -P "$jobs" -I{} bash -c \
  "python3 -c \"import json; c=json.load(open('$cfg')); c['seed_start']={}; c['units']=min($chunk, $end-{}); json.dump(c, open('$out/cfg_{}.json','w'))\" && node '$here/secant_setting.mjs' '$out/cfg_{}.json' '$out/part_{}.jsonl'"
for s in $(seq "$start" "$chunk" $((end - 1))); do cat "$out/part_$s.jsonl"; done > "$out/units.jsonl"
wc -l "$out/units.jsonl"
