#!/bin/bash
# Browser timings for every passing link, one app at a time, in a seeded random
# order, never while a builder or another measurement runs. run.mjs refuses a
# measurement on a busy machine; this waits and tries that link again.
#
#   bash stage2/runner/measure-all.sh [seed]
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="${STAGE2_STATE:-$HOME/.local/state/deco/ui-bench-stage2}"
SEED="${1:-20261206}"
mkdir -p "$STATE/logs"
node -e "
const fs=require('fs'),path=require('path');const runs=path.join('$STATE','runs');
let s=Number('$SEED')>>>0;const rnd=()=>((s=(Math.imul(s,1664525)+1013904223)>>>0)/4294967296);
const list=[];for(const run of fs.readdirSync(runs).sort())for(const f of fs.readdirSync(path.join(runs,run)).sort()){const m=/^score\.(.+)\.json$/.exec(f);if(!m)continue;const r=JSON.parse(fs.readFileSync(path.join(runs,run,f)));if(r.pass)list.push([r.arm,r.rep,m[1]]);}
for(let i=list.length-1;i>0;i--){const j=Math.floor(rnd()*(i+1));[list[i],list[j]]=[list[j],list[i]];}
for(const x of list)console.log(x.join(' '));" | while read -r arm rep link; do
  for try in $(seq 1 240); do
    out="$(node "$HERE/run.mjs" measure --arm "$arm" --rep "$rep" --link "$link" 2>&1)"
    if echo "$out" | grep -q 'Machine too busy'; then sleep 60; continue; fi
    echo "$out" | tail -n 1 | tee -a "$STATE/logs/measure.log"
    break
  done
done
