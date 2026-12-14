#!/bin/bash
set -euo pipefail
echo "[run-contract] run_name=iw12-service pairs_input_spec=manifest12.json,bank/train.csv resume_from=none resume_stage=none decode=greedy eval_dataset_paths=manifest12.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256;do sha256sum -c "$file";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror pair.c -o pair.so
export LIFT=$PWD/pair.so
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import live12
q,c,a=live12.inspect(tokenizer,root)
print('Verified inputs',len(q['channel']),len(q['state']),len(q['dev']),a)
for k in ('channel','state'):
    for i in range(4):live12.sample_batches(q[k],i)
PY
"$PYTHON_BIN" -B check12.py
if test "$#" -eq 1 && test "$1" = --checks;then exit 0;fi
test "$#" -eq 1 && test "$1" = --fit
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir trained
date -u
nice -n 10 timeout 180m "$PYTHON_BIN" -B -u fit12.py >feedback.jsonl
"$PYTHON_BIN" -B judge_service.py trained . >qualification.json
date -u
