#!/bin/bash
set -euo pipefail
: "$STUDY"
v=$STUDY/inkling_warp_v12
cp "$v"/gqa_cpu/{PLAN.md,lock.sh,start.sh,stage.sh,packed_gqa.c,engine_gqa.py,test_engine.py,measure_gqa.py,verify_gqa.py,arm-check.json,LOCK.sha256} .
cp "$v"/siblings/{gqa_pair.c,group_ops.py} "$v"/packed_cpu/{vector.c,checked.py} "$v"/lifts/{pair.c,program12.py,cycle.inc} "$v"/response/{handoff.py,domain.json} .
shasum -a 256 -c LOCK.sha256
