#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md FUNCTIONS.md shape.sh shape_lock.sh shape_stage.sh shape-pins.json gate_shape.py pipe_gqa.py judge_shape.py compose.py worker.mjs program_gqa.mjs gqa12.wgsl
shasum -a 256 ../doppler/{device12.mjs,parse12.mjs,generate12.py} ../siblings/{gqa_pair.c,group_ops.py} ../lifts/{program12.py,pair.c,cycle.inc} ../gqa_cpu/{test_engine.py,engine_gqa.py} ../packed_cpu/checked.py ../../inkling_warp_v9/switch/merkle_sha256.wgsl | sed -E 's@  .*/@  @'
