#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-compact-hem pairs_input_spec=GS12-2B-frozen resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test -d "$MODEL"
test "$(cat status-curve)" = 0
test -s slot-ranks/closing.json
test ! -e phase-session && test ! -e phase-events.jsonl || exit 3
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
for h in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT;do sha256sum -c --quiet "$h.sha256";done
dir=$PWD/live-projections
ph=$dir/phase_service
mac=$dir/integer_complex
base=$dir/two_byte
grid=$dir/integer_service
(cd "$ph";sha256sum -c --quiet LIVE.sha256)
(cd "$base";python3 -B check_product.py amd)
(cd "$grid";python3 -B check_read.py amd)
(cd iw12-fast-active/integer_complex;python3 -B verdict.py native|cmp - measured.json)
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false OMP_DYNAMIC=false
export PRODUCT_LIB=$base/product.so DOT_GRID=$grid/products.so MAP_LIB=$ph/phase.so
export PYTHONPATH=$ph:$mac:$grid:$base:$dir/integer_bridge:$dir/narrow_merge:$dir/narrow_cpu:$dir/lifts:$dir/siblings:$PWD
(cd "$mac";sh compile.sh test; nice -n 15 python3 -B test_maps.py;sh compile.sh live)
nice -n 15 python3 -B - <<'PY'
import json,os,hashlib
from pathlib import Path
for folder,file,key,label in (('two_byte','real-amd.json','PRODUCT_LIB','revision'),
                              ('integer_service','amd-products.json','DOT_GRID','library')):
    row=json.loads((Path('live-projections')/folder/file).read_bytes())
    if hashlib.sha256(Path(os.environ[key]).read_bytes()).hexdigest()!=row[label]:raise ValueError('library')
from phase_session import data
from run import tokenizer
data(tokenizer)
PY
nice -n 15 python3 -B "$dir/response/handoff.py" --send "$MODEL" |
    nice -n 15 python3 -B "$ph/test_ownership.py"|cmp - "$ph/local-roots.json"
nice -n 10 timeout 1h python3 -uB "$ph/phase_session.py" --serve >phase-events.jsonl
test -s phase-session/closing.json
