#!/bin/bash
set -euo pipefail
umask 077
: "$DOPPLER_DIR" "$WEBGPU_DIR"
echo "[run-contract] run_name=iw12-residue-device pairs_input_spec=trials.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=synthetic device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 LP_NUM_THREADS=3
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
shasum -a 256 -c LOCK.sha256 >/dev/null
python3 -B build_shader.py
for file in worker.mjs program_gqa.mjs session.mjs; do node --check "$file"; done
node validate.mjs
export SMALL=$PWD/residue.so
cc -std=c11 -fPIC -shared -Wall -Wextra -Werror -O3 -fsanitize=undefined -fsanitize-undefined-trap-on-error residue.c -o "$SMALL"
if test "$1" = --host;then
  nice -n 15 python3 -B guard_device.py host >repeat.jsonl
  python3 -B - <<'END'
import json
from judge_guard import host_records,need
a=host_records()
b=[json.loads(l) for l in open('repeat.jsonl')]
for rec in (a,b):del rec[0]['checks']['seconds']
need(a==b,'mismatch in C records')
END
  exit 0
fi
test "$1" = --software
test ! -e guard.jsonl
test -e "$VK_DRIVER_FILES"
nice -n 15 timeout 360s python3 -B guard_device.py software >guard.jsonl
python3 -B judge_guard.py guard.jsonl >guard.json
cat guard.json
