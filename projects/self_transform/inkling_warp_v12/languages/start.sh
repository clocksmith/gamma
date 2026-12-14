#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-language pairs_input_spec=cases_lang.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=cases_lang.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256;do sha256sum -c --quiet "$file";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror routed.c -o routed.so
export ROUTED=$PWD/routed.so
export LANG_FILES=$HOME/deco-scratch/iw12-language/tensors
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
from lang_inputs import panel
import full_lora,incremental,peft_session
from pathlib import Path
import json
assert panel(tokenizer)[1]==json.loads(Path('cases_lang.json').read_bytes())
for cls in (incremental.wire(model),peft_session.install(model)):
    full_lora.install(model,cls)
PY
"$PYTHON_BIN" -B check_routed.py
if test "$#" -eq 1 && test "$1" = --checks;then exit 0;fi
test "$#" -eq 1 && test "$1" = --run
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir languages-run
date -u
nice -n 10 timeout 180m "$PYTHON_BIN" -B -u play_language.py --open-development > language-feedback.jsonl
date -u
