#!/bin/bash
set -euo pipefail
: "$STUDY"
v=$STUDY/inkling_warp_v12
cp "$v"/hybrid/{PLAN.md,FUNCTIONS.md,shape.sh,shape_lock.sh,shape_stage.sh,shape-pins.json,gate_shape.py,pipe_gqa.py,judge_shape.py,compose.py,worker.mjs,program_gqa.mjs,gqa12.wgsl,SHAPE.sha256} .
cp "$v"/doppler/{device12.mjs,parse12.mjs,generate12.py} "$v"/siblings/{gqa_pair.c,group_ops.py} "$v"/lifts/{program12.py,pair.c,cycle.inc} "$v"/gqa_cpu/{test_engine.py,engine_gqa.py} "$v"/packed_cpu/checked.py "$STUDY"/inkling_warp_v9/switch/merkle_sha256.wgsl .
shasum -a 256 -c SHAPE.sha256
