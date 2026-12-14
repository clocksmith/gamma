#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-functions pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256;do sha256sum -c --quiet "$file";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LANG_FILES=$HOME/deco-scratch/iw12-language/tensors
export GEN_TOKENIZER=$MODEL/tokenizer.json ACTUAL_PATHS=1
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror routed.c -o routed.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o libgqa12.so
export ROUTED=$PWD/routed.so LIFT=$PWD/libgqa12.so
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import run_functions,group_ops,full_lora,incremental,peft_session
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
PY
"$PYTHON_BIN" -B test_seq.py
if test "$#" -eq 1 && test "$1" = --checks;then exit 0;fi
test "$#" -eq 1 && test "$1" = --functions
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
"$PYTHON_BIN" -B judge_languages.py languages-run . |cmp - language-qualification.json
mkdir functions-run
date -u
nice -n 10 timeout 220m "$PYTHON_BIN" -B -u run_functions.py --functions >functions-log.jsonl
"$PYTHON_BIN" -B grade_functions.py --score functions-run "$GEN_TOKENIZER"
date -u
