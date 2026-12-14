#!/usr/bin/env bash
# Invoke from the provisioned root with the completed rank and two-language jobs.
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-native-two-byte pairs_input_spec=HMPT:fixed-factors resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,slot_calls/slot-inputs.json,speech_tasks/*-inputs.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for state in status-curve status-roles status-speech;do test "$(cat "$state")" = 0;done
test ! -e direct-service
test ! -e direct-session.jsonl
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT;do sha256sum -c --quiet "$file.sha256";done
(cd speech_tasks && sha256sum -c --quiet LOCK.sha256)
base="$PWD/live-projections/two_byte"
(cd "$base" && sha256sum -c --quiet LOCK.sha256 && sha256sum -c --quiet KERNEL.sha256 && sha256sum -c --quiet SERVE.sha256)
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false OMP_DYNAMIC=false
export PRODUCT_LIB="$base/product.so" REGISTER_LIB="$base/registry.so"
export PYTHONPATH="$base:$PWD/speech_tasks:$PWD/slot_calls:$PWD"
test -s "$PRODUCT_LIB"
python3 -B "$base/check_product.py" amd
test "$(sha256sum "$PRODUCT_LIB"|awk '{print $1}')" = "$(python3 -B -c 'import json;print(json.load(open("live-projections/two_byte/real-amd.json"))["revision"])')"
nice -n 15 bash "$base/compile_registry.sh"
nice -n 15 python3 -B "$base/test_read_sites.py"
nice -n 15 python3 -B "$base/requests16.py" "$MODEL/tokenizer.json"|cmp - "$base/requests.json"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
nice -n 12 python3 -B - <<'PY'
from run import tokenizer
import torch,sys
from service16 import prepare
_,layout,_,_,_,ledger=prepare(tokenizer)
print(sys.executable,torch.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
print(ledger['digest'],ledger['packed'],layout['requests'])
PY
nice -n 10 timeout 5h python3 -B -u "$base/service16.py" --serve >direct-session.jsonl
test -s direct-service/closing.json
