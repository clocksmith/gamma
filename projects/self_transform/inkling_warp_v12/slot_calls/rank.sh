#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-32-calls pairs_input_spec=slot_calls/slot-inputs.json:fit resume_from=none resume_stage=none decode=greedy eval_dataset_paths=slot_calls/slot-inputs.json:dev,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT;do sha256sum -c --quiet "$file.sha256";done
test ! -e slot_calls/slot-judge.json
test ! -e slot_calls/fresh.json
test ! -e bank/test.csv
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/libdeskrank.so PYTHONPATH=$PWD/slot_calls:$PWD
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
"$PYTHON_BIN" -B slot_calls/rank_factors.py
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys,json
from run import model,root,tokenizer,Paths
import fit_calls as fc,full_lora,incremental,peft_session
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
data,plan=fc.permitted(tokenizer)
for j in range(4):
    for q,r in zip(fc.cost.order(data['fit'],j,8),plan['fit'][str(j)],strict=True):
        fc.example_batch(q,r)
prepared,_=fc.prompts(tokenizer,data)
for group in ('base','examples'):
    for piece in plan['requests'][group]:
        inputs=[prepared[group][k] for k in piece['keys']]
        p=Paths(inputs)
        fc.need(len(p.ids)==piece['nodes'] and fc.pin(inputs)==piece['stored'],'prefill')
print('All 128 training blocks and all 31 prompt groups matched.')
PY
if test "$#" = 1 && test "$1" = --checks;then exit;fi
test "$#" = 1 && test "$1" = --ranks
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir slot-ranks
date -u
nice -n 10 timeout 11h "$PYTHON_BIN" -B -u slot_calls/fit_calls.py --ranks >call-log.jsonl
date -u
