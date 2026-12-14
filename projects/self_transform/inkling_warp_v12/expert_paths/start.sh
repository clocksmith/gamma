#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-moe-choices pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=precision-run,functions.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for f in LOCK PUBLIC TRAIN LANGUAGE GENERATION INFERENCE PRECISION PATHS;do sha256sum -c --quiet "$f.sha256";done
export OMP_DYNAMIC=false
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/libpaths_gqa.so GEN_TOKENIZER=$MODEL/tokenizer.json
export PYTHONPATH=$PWD/precision/residues:$PWD/precision:$PWD
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import full_lora,incremental,peft_session
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
PY
nice -n 15 "$PYTHON_BIN" -B expert_paths/test_paths.py
test "$1" = --observe
test ! -e paths-run
"$PYTHON_BIN" -B judge_precision.py precision-run . |cmp - precision-verdict.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir paths-run
date -u
nice -n 10 timeout 45m "$PYTHON_BIN" -B -u expert_paths/paths_forward.py --paths > paths-log.jsonl
"$PYTHON_BIN" -B expert_paths/audit_paths.py paths-run precision-run > paths-verdict.json
date -u
