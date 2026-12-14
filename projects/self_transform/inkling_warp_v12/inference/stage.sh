#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v12
test -f GENERATION.sha256
mkdir inference
cp "$v"/inference/{PLAN.md,lock.sh,start.sh,stage.sh,checks.json,full.json,session-check.json} inference/
cp "$v"/inference/{increment.c,merge12.py,live_menu.py,test_merge.py,dry_resident.py,run_resident.py,judge_resident.py} .
cp "$v"/gqa_cpu/{engine_gqa.py,packed_gqa.c,test_engine.py} "$v"/packed_cpu/{vector.c,checked.py} "$v"/generation/audit_functions.py "$v"/punctuation/images.json .
cp "$v"/inference/LOCK.sha256 INFERENCE.sha256
shasum -a 256 -c INFERENCE.sha256
