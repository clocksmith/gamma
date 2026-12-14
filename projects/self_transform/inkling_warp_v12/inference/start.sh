#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-inference pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for f in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 INFERENCE.sha256;do sha256sum -c --quiet "$f";done
export OMP_DYNAMIC=false
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/liblive.so GEN_TOKENIZER=$MODEL/tokenizer.json
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror increment.c gqa_pair.c -lcrypto -o "$LIFT"
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import run_resident,full_lora,incremental,peft_session
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
PY
nice -n 15 "$PYTHON_BIN" -B test_merge.py functions-run images.json |cmp - inference/checks.json
nice -n 15 "$PYTHON_BIN" -B dry_resident.py|cmp - inference/session-check.json
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --resident
test ! -e inference-run
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
date -u
mkdir inference-run
nice -n 10 timeout 135m "$PYTHON_BIN" -B -u run_resident.py --resident > inference-log.jsonl
nice -n 15 "$PYTHON_BIN" -B grade_functions.py --score inference-run "$GEN_TOKENIZER"
"$PYTHON_BIN" -B judge_resident.py inference-run . >inference-judgment.json
date -u
