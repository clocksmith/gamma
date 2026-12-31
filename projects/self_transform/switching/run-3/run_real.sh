#!/bin/bash
# Outer-timeout, file-hash, and GPU-lock wrapper for the real-Inkling switching
# test on Jupiter.
# - Takes a shared non-blocking flock on /run/media/x/models/doe-gpu-timing.lock
#   around the whole run (lock file must already exist; never created).
# - Verifies all 2,141 dopplerx files and all 11 Reploid files via
#   sha256sum -c --quiet before anything opens.
# - Enforces an external 25-minute hard kill (SIGTERM at 25m, SIGKILL 15s later).
# - Uses only REPLOID_DIR/node_modules/dopplerx (one Doppler only), one process, no retry.
# usage: REPLOID_DIR=/path/to/reploid run_real.sh MODEL_DIR NEW_OUT_DIR [extra flags]
set -euo pipefail
umask 077
: "${REPLOID_DIR:?Set REPLOID_DIR to the Reploid folder with node_modules/dopplerx installed}"
if [ $# -lt 2 ]; then
  echo "usage: $0 MODEL_DIR NEW_OUT_DIR [extra flags]" >&2
  exit 2
fi
model_dir="$1"
out_dir="${2%/}"
shift 2

test -d "$model_dir" || { echo "Model folder does not exist: $model_dir" >&2; exit 1; }
test -n "$out_dir" && test ! -e "$out_dir" && test ! -L "$out_dir" || { echo "Output folder exists or is invalid: $out_dir" >&2; exit 1; }
unset DOPPLER_SOURCE_URL

script_dir="$(cd "$(dirname "$0")" && pwd)"
doppler_dir="$REPLOID_DIR/node_modules/dopplerx"
doppler_list="$script_dir/dopplerx-0.3.0-files.sha256"
reploid_list="$script_dir/reploid-files.sha256"
lock_file="/run/media/x/models/doe-gpu-timing.lock"

test -d "$doppler_dir" || { echo "Missing installed dopplerx folder: $doppler_dir" >&2; exit 1; }
test -f "$doppler_list" || { echo "Missing hash list: $doppler_list" >&2; exit 1; }
test -f "$reploid_list" || { echo "Missing hash list: $reploid_list" >&2; exit 1; }
command -v flock >/dev/null 2>&1 || { echo "Missing required command: flock" >&2; exit 1; }
command -v sha256sum >/dev/null 2>&1 || { echo "Missing required command: sha256sum" >&2; exit 1; }
command -v timeout >/dev/null 2>&1 || { echo "Missing required command: timeout" >&2; exit 1; }

# Lock file must already exist; open read-only (<) so it is never created.
test -f "$lock_file" || { echo "GPU timing lock file does not exist (refusing to create it): $lock_file" >&2; exit 1; }
test -r "$lock_file" || { echo "GPU timing lock file is not readable: $lock_file" >&2; exit 1; }
exec 9<"$lock_file"
flock --shared --nonblock 9 || { echo "GPU timing lock is currently held exclusively ($lock_file); stopping without opening model." >&2; exit 1; }

# Verify both pinned .sha256 lists and every file they name before anything opens.
printf '%s  %s\n%s  %s\n' \
  "8921c3a82748251a29c51ae382e43720a05e92f3d5ff077e06b472da05ad938c" "$doppler_list" \
  "05f7f1afc61eb41910c2027ee01a6f02f460360554ceb9e41d872b26457e0470" "$reploid_list" \
  | sha256sum -c --quiet - \
  || { echo "Pinned .sha256 list files failed verification." >&2; exit 1; }
(cd "$doppler_dir" && sha256sum -c --quiet "$doppler_list") \
  || { echo "Installed dopplerx failed sha256sum check against $doppler_list" >&2; exit 1; }
(cd "$REPLOID_DIR" && sha256sum -c --quiet "$reploid_list") \
  || { echo "REPLOID_DIR failed sha256sum check against $reploid_list" >&2; exit 1; }

exec timeout --signal=TERM --kill-after=15s 25m \
  node "$script_dir/switch_real.mjs" --real --model-directory "$model_dir" --out "$out_dir" "$@"
