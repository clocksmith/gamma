#!/bin/bash
set -euo pipefail
umask 077
: "$DOPPLER_DIR" "$WEBGPU_DIR"
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LP_NUM_THREADS=4 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
test -r "$VK_DRIVER_FILES"
test ! -e shape.jsonl
sha256sum -c --quiet SHAPE.sha256
echo "[run-contract] run_name=iw12-gqa-software pairs_input_spec=shape-pins.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=generated device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
export LIFT=$PWD/gs12.so
gcc -std=c11 -fPIC -shared -O3 -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
python3 -B compose.py
for file in worker.mjs program_gqa.mjs session.mjs;do node --check "$file";done
nice -n 12 timeout 600s python3 -B gate_shape.py --device >shape.jsonl
python3 -B judge_shape.py shape.jsonl >shape.json
cat shape.json
