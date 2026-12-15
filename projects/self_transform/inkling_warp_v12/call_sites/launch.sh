#!/usr/bin/env bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-frozen-attribution-sites pairs_input_spec=slot_calls/slot-inputs.json:fit resume_from=none resume_stage=none decode=greedy eval_dataset_paths=slot-ranks/initial.json,slot-ranks/r4-training.json,slot-ranks/r32-training.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test "$(cat status-curve)" = 0
test -f slot-ranks/closing.json
test ! -e call_gradients/base.json
test ! -e call_sites/base.csv.gz
test ! -e slot_calls/slot-judge.json
test ! -e slot_calls/fresh.json
sha256sum -c --quiet slot_calls/FROZEN_FITS.sha256
(cd call_sites && sha256sum -c --quiet LOCK.sha256)
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT;do sha256sum -c --quiet "$file.sha256";done
(cd call_gradients && sha256sum -c --quiet LOCK.sha256)
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export LIFT=$PWD/libdeskrank.so PYTHONPATH=$PWD/call_sites:$PWD/call_gradients:$PWD/slot_calls:$PWD
test -s "$LIFT"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
python3 -B - <<'PY'
import sys,torch,transformers
from run import model,root,tokenizer,Paths
from roles import read,split
import target_loss as loss
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
rows,_,info=split('slot_calls/slot-inputs.json',tokenizer)
assert info==read('call_gradients/splits.json')
for v,m in zip(loss.order(rows,0,8),read('slot_calls/schedule.json')['fit']['0'],strict=True):
    t,y,n=loss.trace(v)
    assert m['n']==n and m['nodes']==len(t.ids) and m['keys']==[r['case'] for r in v]
PY
nice -n 12 python3 -B call_gradients/test_probe.py
nice -n 12 python3 -B call_sites/test_traverse.py
nice -n 12 timeout 4h python3 -B -u call_sites/traverse.py --frozen > call_gradients/trace.jsonl
python3 -B call_gradients/audit_roles.py slot-ranks >call_gradients/verdict.json
