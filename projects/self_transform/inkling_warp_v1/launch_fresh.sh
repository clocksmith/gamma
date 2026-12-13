#!/bin/bash
set -eu
: "${MODEL:?}" "${WATCH_GPU_PID:?}"
sha256sum -c WALK.sha256
sha256sum -c DEPLOY.sha256
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
counter(){
 grep -h '^drm-engine-gfx' /proc/"$WATCH_GPU_PID"/fdinfo/* | sort -u
}
snap=$(counter)
test -n "$snap"
sleep 4
test "$snap" = "$(counter)"
test "$(cat /sys/class/drm/card*/device/gpu_busy_percent)" -le 5
exec timeout --kill-after=10s 25m node confirm.mjs fresh/responses.jsonl
