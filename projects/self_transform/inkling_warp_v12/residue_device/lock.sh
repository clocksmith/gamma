#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md build_shader.py validate.mjs cells.wgsl guard_device.py judge_guard.py guard.sh stage.sh lock.sh host.jsonl
shasum -a 256 ../hybrid/gqa12.wgsl|sed 's@  .*$@  center.wgsl@'
shasum -a 256 ../hybrid/{worker.mjs,pipe_gqa.py,program_gqa.mjs} ../doppler/{device12.mjs,parse12.mjs,generate12.py} ../lifts/{cycle.inc,pair.c,program12.py} ../siblings/group_ops.py ../residues/{residue.c,site_runtime.py} ../stress/trials.json ../inference/merge12.py ../gqa_cpu/engine_gqa.py ../packed_cpu/checked.py ../../inkling_warp_v9/switch/merkle_sha256.wgsl |sed -E 's@  .*/@  @'
