#!/bin/bash
set -euo pipefail
shopt -s dotglob
: "$DOPPLER_DIR" "$WEBGPU_DIR"
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LP_NUM_THREADS=4 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
test -r "$VK_DRIVER_FILES"
test ! -e events.jsonl
sha256sum -c LOCK.sha256
echo "[run-contract] run_name=iw12-doppler pairs_input_spec=expected.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=generated device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
export LIFT=$PWD/ops.so
gcc -O3 -std=c11 -Wall -Wextra -Werror -shared -fPIC pair.c -o ops.so
d=$(mktemp -d)
trap 'rm -f "$d"/{clean,overflow,nan}/*.bin; rmdir "$d"/{clean,overflow,nan} "$d"' EXIT
nice -n 10 python3 -B generate12.py "$d" | cmp - expected.json
cp expected.json "$d/"
trap 'rm -f "$d"/{clean,overflow,nan}/*.bin "$d"/expected.json; rmdir "$d"/{clean,overflow,nan} "$d"' EXIT
nice -n 10 node test_device.mjs host "$d"
nice -n 10 timeout 300s node test_device.mjs software "$d" >events.jsonl
tail -1 events.jsonl
