#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-punctuation pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 CUE.sha256;do sha256sum -c --quiet "$file";done
test "$#" = 1 && test "$1" = --cue
test ! -e cue-run
source prepare.sh
export LANG_FILES=$HOME/deco-scratch/iw12-language/tensors
export GEN_TOKENIZER=$MODEL/tokenizer.json ACTUAL_PATHS=1
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror routed.c -o routed.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o libgqa12.so
export ROUTED=$PWD/routed.so LIFT=$PWD/libgqa12.so
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
date -u
mkdir cue-run
nice -n 10 timeout 35m python3 -B -u run_cue.py --cue >cue-log.jsonl
python3 -B judge_cue.py cue-run functions-run images.json >cue-score.json
date -u
