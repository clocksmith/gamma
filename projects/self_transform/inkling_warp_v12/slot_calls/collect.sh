#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-argument-features pairs_input_spec=slot_calls/slot-inputs.json:fit resume_from=none resume_stage=none decode=greedy eval_dataset_paths=slot_calls/slot-inputs.json:dev device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE;do sha256sum -c --quiet "$file.sha256";done
test ! -e slot_calls/slot-judge.json
test ! -e bank/test.csv
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/libslots.so PYTHONPATH=$PWD/slot_calls:$PWD
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
"$PYTHON_BIN" -B - <<'PY'
from run import model,root,tokenizer
import torch,transformers,sys,json
import capture_calls,full_lora,incremental,peft_session
from slot_data import load
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
for group in load('slot_calls/slot-inputs.json','slot_calls/slot-layout.json').values():
    for item in group:capture_calls.marks(item,tokenizer)
PY
if test "$#" = 1 && test "$1" = --checks;then exit;fi
test "$#" = 1 && test "$1" = --features
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir slots-out
date -u
nice -n 10 timeout 65m "$PYTHON_BIN" -B -u slot_calls/capture_calls.py --features >slots-log.jsonl
date -u
