#!/bin/bash
# One isolated GPU process, only while the live provider is idle.
set -eu
: "${MODEL:?}" "${WATCH_GPU_PID:?}"
case "$1" in
 inverse) run=inverse.mjs; manifest=INVERSE.sha256;;
 diagnose) run=diagnose.mjs; manifest=DIAG.sha256;;
 protect) run=protect.mjs; manifest=PROTECT.sha256;;
 *) exit 2;;
esac
if [ "$1" != diagnose ]; then test ! -e "$2"; fi
sha256sum -c WALK.sha256
sha256sum -c "$manifest"
counter() { grep -h '^drm-engine-gfx' /proc/"$WATCH_GPU_PID"/fdinfo/* | sort -u; }
snap=$(counter)
test -n "$snap"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
sleep 4
test "$snap" = "$(counter)"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
echo "[run-contract] run_name=$1 pairs_input_spec=$manifest resume_from=none resume_stage=none decode=greedy eval_dataset_paths=$manifest device=AMD-WebGPU schedule=mixed_from_start runtime_mode=dopplerx-0.2.10 sweep_mode=live"
exec timeout --kill-after=10s 14m node "$run" "$2"
