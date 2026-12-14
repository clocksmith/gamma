#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v12
test -f INFERENCE.sha256
mkdir -p precision/{residues,lifts}
cp "$v"/precision/{PLAN.md,start.sh,stage.sh,lock.sh} precision/
cp "$v"/precision/{precision_math,run_precision,judge_precision,test_precision}.py .
cp "$v"/residues/{enumerate_codes.py,expect.py,residue.c,site_runtime.py} precision/residues/
cp "$v"/residues/observed.jsonl "$v"/response/{domain.json,handoff.py} precision/
cp "$v"/lifts/cycle.inc precision/lifts/
cp "$v"/precision/LOCK.sha256 PRECISION.sha256
shasum -a 256 -c PRECISION.sha256
