#!/bin/bash
set -euo pipefail
src=$STUDY/inkling_warp_v12
test -f GENERATION.sha256
mkdir punctuation
cp "$src"/punctuation/{PLAN.md,start.sh,lock.sh,stage.sh} punctuation/
cp "$src"/punctuation/{run_cue.py,intervene.py,images.json,judge_cue.py} "$src"/generation/geometry.json .
cp "$src"/punctuation/LOCK.sha256 CUE.sha256
shasum -a 256 -c CUE.sha256
