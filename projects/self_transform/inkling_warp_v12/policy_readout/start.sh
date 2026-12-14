#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-outside pairs_input_spec=outside-layout.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=policies.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 POLICIES.sha256 OUTSIDE.sha256
do sha256sum -c --quiet "$file";done
source prepare.sh
export LIFT=$PWD/libedit12.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
python3 -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model
import run_outside,run_policy,full_lora,incremental,peft_session
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
PY
python3 -B test_outside.py "$MODEL/tokenizer.json"
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --readout
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir outside-run
date -u
nice -n 10 timeout 45m python3 -B -u run_outside.py --readout > outside-log.jsonl
python3 -B audit_outside.py outside-run . > outside-verdict.json
date -u
