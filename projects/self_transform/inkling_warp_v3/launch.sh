#!/bin/bash
set -eu
: "${MODEL:?}" "${WATCH_GPU_PID:?}"
if [ "$1" = smoke ]; then test ! -e "$2"; fi
case "$1" in
 smoke) runner=smoke.mjs;;
 qualify) runner=qualify.mjs; sha256sum -c RUN.sha256 >&2;;
 *) exit 2;;
esac
counter(){ grep -h '^drm-engine-gfx' /proc/"$WATCH_GPU_PID"/fdinfo/* | sort -u; }
snap=$(counter)
test -n "$snap"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
sleep 4
test "$snap" = "$(counter)"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
if [ "$runner" = smoke.mjs ]; then
 timeout 20s node smoke.mjs >"$2"
 test "$snap" = "$(counter)"
else
 echo "[run-contract] run_name=iq03 pairs_input_spec=RUN.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=diagnostic.json device=AMD-WebGPU schedule=mixed_from_start runtime_mode=dopplerx-0.2.10 sweep_mode=live"
 exec timeout --kill-after=10s 12m node "$runner" "$2"
fi
