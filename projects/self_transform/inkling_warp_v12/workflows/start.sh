#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-policies pairs_input_spec=policies.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=policies.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for f in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 POLICIES.sha256;do sha256sum -c --quiet "$f";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
export POLICY_GRAPH=1 POLICY_TOKENIZER=$MODEL/tokenizer.json LIFT=$PWD/libgqa12.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import run_policy,full_lora,incremental,peft_session
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
PY
"$PYTHON_BIN" -B test_policy.py
"$PYTHON_BIN" -B policy_rules.py|cmp - symbolic.json
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --policies
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir policies-run
date -u
nice -n 10 timeout 200m "$PYTHON_BIN" -B -u run_policy.py --policies > policies-log.jsonl
"$PYTHON_BIN" -B grade_policy.py --score policies-run "$POLICY_TOKENIZER"
date -u
