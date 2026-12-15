#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-calls-eval pairs_input_spec=slot_calls/slot-inputs.json:fit resume_from=slot_calls/FROZEN_FITS.sha256 resume_stage=after_all_frozen decode=greedy eval_dataset_paths=slot_calls/slot-inputs.json:dev,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT slot_calls/RESTART slot_calls/FROZEN_FITS;do sha256sum -c --quiet "$file.sha256";done
test ! -e slot_calls/slot-judge.json
test ! -e slot_calls/fresh.json
test ! -e bank/test.csv
test -z "$(find slot-ranks -name '*.private' -print -quit)"
test ! -e slot-ranks/reopened.json
test ! -e decode-log.jsonl
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
source prepare.sh
export LIFT=$PWD/libdeskrank.so
export PYTHONPATH=$PWD/slot_calls:$PWD
PYTHON_BIN=$(command -v python3)
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$PYTHON_BIN" -B slot_calls/resume_evaluation.py "$work/decode"
export PYTHONPATH=$work/decode:$PYTHONPATH
"$PYTHON_BIN" -P -B - <<'PY'
import torch,transformers,sys,json
from pathlib import Path
from run import model,root,tokenizer,Paths
import evaluate_frozen as fc,incremental,stream12
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu',flush=True)
data,plan=fc.permitted(tokenizer)
prepared,_=fc.prompts(tokenizer,data)
counters=[]
for group in ('base','examples'):
    for piece in plan['requests'][group]:
        inputs=[prepared[group][k] for k in piece['keys']]
        p=Paths(inputs)
        fc.need(len(p.ids)==piece['nodes'] and fc.pin(inputs)==piece['stored'],'prefill')
        s=stream12.Shared(p,inputs,fc.LIMIT)
        fc.need(s.n==len(inputs) and s.limit==max(map(len,inputs))+fc.LIMIT,'setup')
        counters.append(s.n)
for count,maximum in [(17,1024),(1,1025),(0,1024),(1,0)]:
    try:incremental.Cache(count,maximum)
    except ValueError:continue
    raise ValueError('cache guards')
for r in fc.RANKS:
    key='r'+str(r)
    raw=(fc.OUT/(key+'.bin')).read_bytes()
    q=fc.read(fc.OUT/(key+'-fit.json'))
    fc.need(q['packet']==dict(bytes=len(raw),sha=fc.digest(raw)) and len(q['steps'])==96 and
            fc.rf.pack(fc.rf.unpack(raw),r)==raw,'adapter parity')
print('Verified frozen files and all cache dimensions',counters,flush=True)
PY
if [[ "$1" == --checks ]];then exit;fi
test "$1" = --evaluate
test ! -e slot-ranks/interrupted-retention.json
mv slot-ranks/base-retention.json slot-ranks/interrupted-retention.json
date -u
nice -n 10 timeout 8h "$PYTHON_BIN" -P -B -u "$work/decode/evaluate_frozen.py" --ranks >decode-log.jsonl
test -s slot-ranks/closing.json
sha256sum -c --quiet slot_calls/FROZEN_FITS.sha256
date -u
