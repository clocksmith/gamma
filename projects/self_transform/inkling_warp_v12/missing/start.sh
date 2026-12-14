#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-mi-fit pairs_input_spec=policies.json:B-FIT resume_from=none resume_stage=none decode=greedy eval_dataset_paths=retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
test ! -e query.json
test ! -e missing/query.json
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES DECISIONS MISSING;do sha256sum -c --quiet "$file.sha256";done
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/lib_mi.so PYTHONPATH="$PWD/missing:$PWD"
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys,json
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import fit_vale,full_lora,incremental,peft_session,policy_audit,audit_decisions,audit_fit
from pathlib import Path
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
if policy_audit.report(Path('policies-run'),Path('.'))!=json.loads(Path('policies-verdict.json').read_bytes()):
    raise ValueError('original reference')
if audit_decisions.check(Path('decisions-run'),Path('.'))!=json.loads(Path('decision-verdict.json').read_bytes()):
    raise ValueError('revised reference')
PY
"$PYTHON_BIN" -B missing/test_vale.py > missing-synthetic.json
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --train
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir missing-run
date -u
nice -n 10 timeout 235m "$PYTHON_BIN" -B -u missing/fit_vale.py --train >missing-log.jsonl
"$PYTHON_BIN" -B missing/audit_fit.py missing-run . retain.json >missing-fit.json
date -u
