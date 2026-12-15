#!/usr/bin/env bash
# From the frozen worker's service directory, only after the scored phase replay.
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-heads-service pairs_input_spec=GS12-vs-side-and-q2 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test -d "$MODEL"
for job in curve roles phase; do test "$(cat status-$job)" = 0; done
test -s slot-ranks/closing.json
test -s phase-session/closing.json
test ! -e head-session && test ! -e head-events.jsonl || exit 3
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
for h in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT; do sha256sum --quiet -c "$h.sha256"; done
dir=$PWD/live-projections
ph=$dir/phase_service
burst=$dir/head_service
active=$PWD/iw12-fast-active/inactive_heads
(cd "$ph"; sha256sum -c --quiet LIVE.sha256)
(cd "$active"; sha256sum -c --quiet LOCK.sha256; sha256sum -c --quiet native/run.sha256)
(cd "$burst"; sha256sum -c --quiet LIVE.sha256)
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false OMP_DYNAMIC=false
export PRODUCT_LIB=$dir/two_byte/product.so DOT_GRID=$dir/integer_service/products.so MASK_LIB=$active/native/maps.so
export MAP_LIB=$MASK_LIB HYBRID_DOT=$active/native/reads.so
export PYTHONPATH=$burst:$active:$ph:$dir/integer_complex:$dir/integer_service:$dir/two_byte:$dir/integer_bridge:$dir/narrow_merge:$dir/narrow_cpu:$dir/lifts:$dir/siblings:$PWD
nice -n 15 python3 -B - <<'PY'
from pathlib import Path
import hashlib,json,os
def read(name):return json.loads(Path(name).read_bytes())
def check(b):
    if not b:raise ValueError('verification failed')
admit=read('live-projections/head_service/admission.json')
for file,sha in admit['worker'].items():
    check(hashlib.sha256(Path(file).read_bytes()).hexdigest()==sha)
check(not admit['rank_eligible'] and admit['phase_exact'] and admit['phase_bc_equal'])
check(read('phase-session/closing.json')['stamp']['full']==admit['checkpoint'])
check(hashlib.sha256(Path(os.environ['PRODUCT_LIB']).read_bytes()).hexdigest()==read('live-projections/two_byte/real-amd.json')['revision'])
from phase_session import data
from run import tokenizer
data(tokenizer)
PY
nice -n 15 python3 -B "$dir/response/handoff.py" --send "$MODEL" |
    nice -n 15 python3 -B "$burst/smoke.py" |cmp - "$burst/verified-roots.json"
nice -n 10 timeout 3h python3 -Bu "$burst/head_replay.py" --serve >head-events.jsonl
test -s head-session/closing.json
