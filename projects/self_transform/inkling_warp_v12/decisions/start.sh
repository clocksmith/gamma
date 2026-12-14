#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-branch pairs_input_spec=policies.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=policies.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 POLICIES.sha256 DECISIONS.sha256;do sha256sum -c --quiet "$file";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/libbranch12.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys,json
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import run_decisions,full_lora,incremental,peft_session,policy_audit
from pathlib import Path
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
if policy_audit.report(Path('policies-run'),Path('.'))!=json.loads(Path('policies-verdict.json').read_bytes()):
    raise ValueError('uncertain previous failure')
PY
"$PYTHON_BIN" -B test_decisions.py "$MODEL/tokenizer.json"|cmp - trie.json
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --train
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir decisions-run
date -u
nice -n 10 timeout 95m "$PYTHON_BIN" -B -u run_decisions.py --train > decisions-log.jsonl
"$PYTHON_BIN" -B score_decisions.py decisions-run "$MODEL/tokenizer.json"
"$PYTHON_BIN" -B audit_decisions.py decisions-run . >decision-verdict.json
date -u
