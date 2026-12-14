#!/bin/bash
set -euo pipefail
test "$#" -ge 1
for name in "$@";do
  case "$name" in split|adjacent|heads|tied) ;; *) exit 2;;esac
done
dest=lift-$1
echo "[run-contract] run_name=iw12-$dest pairs_input_spec=manifest12.json,bank/train.csv resume_from=none resume_stage=none decode=greedy eval_dataset_paths=manifest12.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for name in LOCK PUBLIC TRAIN TRIAL;do sha256sum -c "$name.sha256";done
test ! -e bank/test.csv
source prepare.sh
PYTHON_BIN=$(command -v python3)
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror pair.c -o pair.so
export LIFT=$PWD/pair.so
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import tokenizer,root
from live12 import inspect
inspect(tokenizer,root)
PY
"$PYTHON_BIN" -B check_trial.py
"$PYTHON_BIN" -B judge_service.py trained .|cmp - qualification.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir "$dest"
date -u
nice -n 10 timeout 720m "$PYTHON_BIN" -B -u trial12.py "$dest" "$@" >"$dest.jsonl"
"$PYTHON_BIN" -B audit_trial.py "$dest" . trained >"$dest-verdict.json"
date -u
