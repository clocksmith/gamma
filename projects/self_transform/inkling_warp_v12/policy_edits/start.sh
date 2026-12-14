#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-policy-edit pairs_input_spec=policies.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=policies.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 POLICIES.sha256 ENACT.sha256;do sha256sum -c --quiet "$file";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/libedit12.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys,json
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import enact,full_lora,incremental,peft_session,policy_audit,audit_enact
from pathlib import Path
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
v=policy_audit.report(Path('policies-run'),Path('.'))
if v!=json.loads(Path('policies-verdict.json').read_bytes()) or not any(gate['qualified'] for gate in v['enroll'].values()):
    raise ValueError('teacher or receipt')
PY
"$PYTHON_BIN" -B test_enact.py
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --fit
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir enacted
date -u
nice -n 10 timeout 305m "$PYTHON_BIN" -B -u enact.py --fit > enacted-log.jsonl
"$PYTHON_BIN" -B score_enact.py enacted "$MODEL/tokenizer.json"
"$PYTHON_BIN" -B audit_enact.py enacted . > enacted-verdict.json
date -u
