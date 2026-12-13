#!/bin/bash
set -euo pipefail
: "${MODEL:?}" "${WATCH_GPU_PID:?}"
case "$1" in smoke|base|prompt|check) ;; *) exit 2;; esac
sha256sum --strict -c "cache-run.sha256" >&2
test ! -e "$2"
counter(){ grep -h '^drm-engine-gfx' /proc/"$WATCH_GPU_PID"/fdinfo/* | sort -u; }
snap=$(counter)
test -n "$snap"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
sleep 4
test "$snap" = "$(counter)"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
echo "[run-contract] run_name=iw7-$1 pairs_input_spec=cache-run.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=cache-run.sha256 device=AMD-WebGPU schedule=mixed_from_start runtime_mode=dopplerx-0.2.10 sweep_mode=live"
exec timeout --kill-after=10s 15m node cache-run.mjs "$2" "$1"
