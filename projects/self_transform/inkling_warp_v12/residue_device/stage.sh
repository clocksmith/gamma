#!/bin/bash
set -euo pipefail
p=$STUDY/inkling_warp_v12
cp "$p"/residue_device/{PLAN.md,build_shader.py,validate.mjs,cells.wgsl,guard_device.py,judge_guard.py,guard.sh,stage.sh,lock.sh,host.jsonl,LOCK.sha256} .
cp "$p"/hybrid/{worker.mjs,pipe_gqa.py,program_gqa.mjs} .
cp "$p"/hybrid/gqa12.wgsl center.wgsl
cp "$p"/doppler/{device12.mjs,parse12.mjs,generate12.py} "$p"/lifts/{cycle.inc,pair.c,program12.py} "$p"/siblings/group_ops.py .
cp "$p"/residues/{residue.c,site_runtime.py} "$p"/stress/trials.json "$p"/inference/merge12.py .
cp "$p"/gqa_cpu/engine_gqa.py "$p"/packed_cpu/checked.py "$STUDY"/inkling_warp_v9/switch/merkle_sha256.wgsl .
shasum -a 256 -c LOCK.sha256
