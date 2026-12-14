#!/bin/bash
# Start from the already staged CPU model and the completed comparison arms.
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-integer-session pairs_input_spec=HMPT:frozen-packets resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,slot_calls/slot-inputs.json,speech_tasks/*-inputs.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e integer-session && test ! -e integer-events.jsonl || exit 3
for file in status-curve status-roles status-speech status-direct;do test "$(cat "$file")" = 0;done
test -s direct-service/closing.json
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT;do sha256sum -c --quiet "$file.sha256";done
(cd speech_tasks && sha256sum -c --quiet LOCK.sha256)
grid=$PWD/live-projections/integer_service
base=$PWD/live-projections/two_byte
(cd "$base";for lock in LOCK KERNEL SERVE;do sha256sum -c --quiet "$lock.sha256";done)
(cd "$grid";for lock in DOT RUNTIME ADMIT;do sha256sum -c --quiet "$lock.sha256";done)
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false OMP_DYNAMIC=false
export PRODUCT_LIB=$base/product.so GRID_LIB=$grid/bridge.so DOT_GRID=$grid/products.so
export PYTHONPATH=$grid:$base:$grid/../integer_bridge:$grid/../narrow_merge:$grid/../narrow_cpu:$PWD/speech_tasks:$PWD/slot_calls:$PWD
(cd "$base"; python3 -B check_product.py amd)
(cd "$grid"; python3 -B check_read.py amd)
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
nice -n 15 python3 -B - <<'PY'
import os,hashlib,json
from pathlib import Path
for folder,file,key in (('two_byte','real-amd.json','PRODUCT_LIB'),('integer_service','amd-products.json','DOT_GRID')):
    row=json.loads((Path('live-projections')/folder/file).read_bytes())
    if hashlib.sha256(Path(os.environ[key]).read_bytes()).hexdigest()!=row['revision' if key=='PRODUCT_LIB' else 'library']:raise ValueError('library')
from run import tokenizer
from service16 import prepare
from holder import digest
import full_grid,torch
oracle=full_grid.read(full_grid.HERE/'expected.json')
_,layout,_,f,_p,cost=prepare(tokenizer)
if not (oracle['eligible'] and not oracle['fixture'] and oracle['decoded']==digest(f).hex()==cost['digest']):raise ValueError('inputs')
print('admitted',cost['digest'],torch.__version__,torch.get_num_threads())
PY
nice -n 10 timeout 5h python3 -B -u "$grid/full_grid.py" --serve >integer-events.jsonl
test -s integer-session/closing.json
