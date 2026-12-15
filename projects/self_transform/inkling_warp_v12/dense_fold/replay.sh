#!/bin/bash
source "$(dirname "$0")/env.sh"
test -d "$MODEL"
WITH_TENSORS=1 bash verify.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export GRID_LIB=$work/fold.so
bash build.sh
send(){
    nice -n 15 python3 -B ../response/handoff.py --send "$MODEL"
}
send|nice -n 15 python3 -B expect.py --stream|cmp - expected.json
send|nice -n 15 python3 -B check.py --stream >"$work/live.json"
python3 -B audit.py "$work/live.json"
