#!/bin/bash
set -euo pipefail
: "$STUDY"
p=$STUDY/inkling_warp_v12
test -e GENERATION.sha256
test -e functions-run/closing.json
test -e shape.json
mkdir hybrid
mkdir hybrid/shape
(cd hybrid/shape;bash "$p"/hybrid/shape_stage.sh)
while read -r sha file;do
    if test -e "$file";then cmp "hybrid/shape/$file" "$file";else cp "hybrid/shape/$file" .;fi
done < <(grep -v '  PLAN.md$' hybrid/shape/SHAPE.sha256)
cp hybrid/shape/SHAPE.sha256 .
cp "$p"/hybrid/{lock.sh,start.sh,stage.sh} hybrid/
cp "$p"/hybrid/{deployed.py,judge_hybrid.py,HYBRID.sha256} "$p"/generation/audit_functions.py .
shasum -a 256 -c HYBRID.sha256
shasum -a 256 -c GENERATION.sha256
