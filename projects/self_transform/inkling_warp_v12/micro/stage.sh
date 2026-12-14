#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v12
test -f GENERATION.sha256
mkdir micro
cp "$v"/micro/{PLAN.md,lock.sh,stage.sh,start.sh,checks.json} micro/
cp "$v"/micro/{micro_fit,micro_lowrank,micro_pair,run_micro,test_micro,judge_micro}.py "$v"/generation/audit_functions.py .
cp "$v"/micro/LOCK.sha256 MICRO.sha256
shasum -a 256 -c MICRO.sha256
