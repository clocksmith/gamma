#!/bin/bash
set -euo pipefail
test "$#" -ge 1
case "$1" in
  --checks|--run) test "$#" -eq 1;dest=centered;;
  *)
    for k in "$@";do case "$k" in split|adjacent|heads|tied) ;; *) exit 2;;esac;done
    dest=focus-$1;;
esac
echo "[run-contract] run_name=iw12-$dest pairs_input_spec=manifest12.json,bank/train.csv resume_from=none resume_stage=none decode=greedy eval_dataset_paths=manifest12.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for name in LOCK PUBLIC TRAIN TRIAL CONTRAST;do sha256sum -c "$name.sha256";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror pair.c -o pair.so
export LIFT=$PWD/pair.so
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import tokenizer,root
import center12,judge_center,live12
data=live12.inspect(tokenizer,root)[0]
text,info=center12.explanatory(data,tokenizer)
if info["sha"]!=judge_center.PROMPT:raise ValueError("changed prompt")
print("Verified attribute context",info["context"],"tokens")
PY
"$PYTHON_BIN" -B check12x.py
if test "$1" = --checks;then exit 0;fi
"$PYTHON_BIN" -B judge_service.py trained .|cmp - qualification.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
date -u
mkdir "$dest"
if test "$dest" = centered;then
    "$PYTHON_BIN" -B joint12.py . trained trained >reference-joint.json
    "$PYTHON_BIN" -B second12.py . trained trained reference-joint.json
    nice -n 10 timeout 180m "$PYTHON_BIN" -B -u center12.py --run >centered.jsonl
    "$PYTHON_BIN" -B judge_center.py trained centered . >contrast-verdict.json
    if test -f centered/float-joint.json;then
        "$PYTHON_BIN" -B judge_service.py centered . >centered-quality.json
        "$PYTHON_BIN" -B joint12.py . centered centered >centered-joint.json
        "$PYTHON_BIN" -B second12.py . centered centered centered-joint.json
    fi
else
    "$PYTHON_BIN" -B judge_center.py trained centered .|cmp - contrast-verdict.json
    nice -n 10 timeout 720m "$PYTHON_BIN" -B -u center_trial.py "$dest" "$@" >"$dest.jsonl"
    "$PYTHON_BIN" -B judge_retarget.py "$dest" . trained centered >"$dest-verdict.json"
fi
date -u
