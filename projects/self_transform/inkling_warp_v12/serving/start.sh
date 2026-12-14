#!/bin/bash
set -euo pipefail
echo "[run-contract] run_name=iw12-resident pairs_input_spec=manifest12.json,bank/train.csv resume_from=none resume_stage=none decode=greedy eval_dataset_paths=manifest12.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test $# = 1 && test "$1" = --serve
test ! -e bank/test.csv
for name in LOCK PUBLIC TRAIN TRIAL CONTRAST SERVING;do sha256sum -c "$name.sha256";done
source prepare.sh
export OMP_DYNAMIC=false LIFT="$PWD/clock12.so"
gcc -std=c11 -march=native -fopenmp -O3 -fPIC -shared -Wall -Wextra -Werror vector.c -lcrypto -o "$LIFT"
PYTHON_BIN=$(command -v python3)
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import tokenizer,root
import live12
live12.inspect(tokenizer,root)
PY
"$PYTHON_BIN" -B check_live.py
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
date -u
mkdir resident12
nice -n 10 timeout 160m "$PYTHON_BIN" -B -u serve12.py --serve >live.jsonl
"$PYTHON_BIN" -B judge_live.py resident12 . >live-verdict.json
date -u
