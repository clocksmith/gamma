#!/bin/bash
set -euo pipefail
: "${WATCH_GPU_PID:?}"
test ! -e hardware.json
counter(){ grep -h '^drm-engine-gfx' /proc/"$WATCH_GPU_PID"/fdinfo/* |sort -u; }
before=$(counter)
test -n "$before"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
sleep 4
test "$before" = "$(counter)"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
sha256sum -c plan.sha256
echo "[run-contract] run_name=iw9-switch pairs_input_spec=GATE.md resume_from=none resume_stage=none decode=binary eval_dataset_paths=../d1.jsonl device=AMD-WebGPU schedule=mixed_from_start runtime_mode=standalone sweep_mode=after_train"
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.json
timeout --kill-after=3s 90s node bench.mjs hardware > hardware.json
test "$before" = "$(counter)"
tail -10 hardware.json
