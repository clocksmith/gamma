#!/bin/bash
# QUICK.md's round for one skill. Set MODEL to the checkpoint folder. The folder holds PINS.sha256 and every file that it names.
# usage: quick.sh NAME OPTIONS..., with quick.py's own options. Row 14's pins name this file as it was when it took five fixed options.
# DEVICE=cuda runs it on the GPU, with the CPU's readings in saved.pt. It then stops itself when under 30 GB is available, since the GPU shares that memory.
# FREE is how many kB have to be available before it starts, 64 GB unless given.
set -uo pipefail
umask 077
: "${MODEL:?}"
name=quick-$1 device=${DEVICE:-cpu} python=python3 mode=cpu threads=6
if test "$device" = cuda; then
    python=~/.venvs/self-edit-therock/bin/python mode=normal_rocm threads=4
    set -- "$@" --device cuda --saved saved.pt
else
    export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
fi
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=$threads OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=$threads OMP_DYNAMIC=false
available() { awk '/MemAvailable/ {print $2}' /proc/meminfo; }
cd "$(dirname "$0")"
test ! -e "$name" || { echo "$name exists"; exit 1; }
until test "$(available)" -gt "${FREE:-64000000}"; do sleep 20; done
sha256sum --quiet -c PINS.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=$name pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=$device schedule=arms_in_turn runtime_mode=$mode sweep_mode=after_train" > "$name.log"
rc=0
nice -n 12 "$python" -Bu quick.py "$name" requests.jsonl examples.jsonl --adapter lora "${@:2}" >> "$name.log" 2>&1 &
job=$!
while test "$device" = cuda && kill -0 "$job" 2>/dev/null; do
    test "$(available)" -gt 30000000 || { echo "stopped: under 30 GB available" >> "$name.log"; kill "$job"; }
    sleep 1
done
wait "$job" || rc=$?
echo "$rc" > "$name.status"
