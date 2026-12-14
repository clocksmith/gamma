#!/bin/bash
set -euo pipefail
umask 077
: "$DOPPLER_DIR" "$WEBGPU_DIR"
echo "[run-contract] run_name=iw12-functions-hybrid pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for f in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 HYBRID.sha256; do sha256sum -c --quiet "$f";done
sha256sum -c --quiet <(sed 's@  PLAN.md$@  hybrid/shape/PLAN.md@' SHAPE.sha256)
test ! -e bank/test.csv
test ! -e hybrid-run
test -r functions-run/closing.json
python3 -B judge_shape.py shape.jsonl|cmp - shape.json
source prepare.sh
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LP_NUM_THREADS=4 LIFT=$PWD/libgqa12.so
test -r "$VK_DRIVER_FILES"
gcc -O3 -march=native -fopenmp -std=c11 -fPIC -shared -Wextra -Wall -Werror gqa_pair.c -o "$LIFT"
python3 -B compose.py
PYTHON_BIN=$(command -v python3)
"$PYTHON_BIN" -B - <<'PY'
import torch,sys,transformers
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
import run,deployed,judge_hybrid
from pathlib import Path
for tag in ['sibling','cross','real','rank4','q2']:deployed.packet(tag)
PY
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir hybrid-run
date -u
nice -n 10 timeout 160m "$PYTHON_BIN" -B -u deployed.py --hybrid >hybrid-log.jsonl
"$PYTHON_BIN" -B grade_functions.py --score hybrid-run "$MODEL/tokenizer.json"
"$PYTHON_BIN" -B judge_hybrid.py hybrid-run functions-run . >hybrid-outcome.json
date -u
