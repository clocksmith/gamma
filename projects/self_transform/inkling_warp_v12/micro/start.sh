#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-micro pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 MICRO.sha256;do sha256sum -c --quiet "$file";done
test ! -e micro-run
source prepare.sh
export LIFT=$PWD/libgqa12.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
nice -n 15 python3 -B test_micro.py |cmp - micro/checks.json
python3 -B - <<'PY'
from run import model,root,tokenizer
import run_micro,torch
print(torch.__version__,torch.get_num_threads(),torch.cuda.is_available())
PY
if test "$#" -eq 1 && test "$1" = --check;then exit 0;fi
test "$#" = 1 && test "$1" = --fit
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir micro-run
date -u
nice -n 10 timeout 180m python3 -B -u run_micro.py --fit >micro-log.jsonl
python3 -B grade_functions.py --score micro-run "$MODEL/tokenizer.json"
python3 -B judge_micro.py micro-run . functions-run >micro-judgment.json
date -u
