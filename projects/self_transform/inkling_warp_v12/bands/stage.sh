#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v12
test -f SPLIT.sha256
mkdir -p bands
cp "$v"/bands/{PLAN.md,session_lock.sh,directory.py,direct.c,start.sh,stage.sh,band_forward.py,judge_band.py,matrices.jsonl} bands/
cp "$v"/carry/carry.c bands/
cp "$v"/bands/SESSION.sha256 BAND.sha256
shasum -a 256 -c BAND.sha256
