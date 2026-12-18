#!/bin/bash
set -euo pipefail
umask 077
phase=$1
[[ "$phase" == local || "$phase" == peer ]]
: "${MODEL:?provisioned weights}"
: "${BLAKE:?verifier}"
test ! -e "$phase"
test ! -e labels.json
test ! -e decisions.jsonl
echo "[run-contract] run_name=coda_skip_$phase pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=binary_argmax eval_dataset_paths=requests.jsonl device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=after_train"
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
sha256sum --quiet -c WORKER.sha256
sha256sum --quiet -c INPUTS.sha256
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
start=$(date +%s%N)
gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror fast.c -lm -o expert.so
built=$(date +%s%N)
if [[ "$phase" == local ]]; then
  test ! -e choices.json
  test ! -e peer
  test "$(sha256sum "$BLAKE" | cut -d ' ' -f1)" = 8b10e1697b9eac0c479c7aff1f4789bf4226f98f7c4b6f26cc55052723f57985
  timeout 600 nice -n 12 node check.mjs "$MODEL" "$BLAKE" >verified.json
else
  : "${QWEN:?helper model}"
  : "${RUNTIME:?helper runtime}"
  test ! -e local
  test -s choices.json
fi
launch=$(date +%s%N)
timeout 10800 nice -n 12 python3 -Bu physical.py "$phase"
python3 -B - "$phase" "$start" "$built" "$launch" "$(date +%s%N)" <<'PY'
from pathlib import Path
import sys
from common import sha, write
folder=Path(sys.argv[1])
a,b,c,d=map(int,sys.argv[2:])
write(folder/'ledger.json',dict(total_ns=d-a,build_ns=b-a,verify_ns=c-b,process_ns=d-c,
      receipt=sha(folder/'receipt.json'), inputs=sha('INPUTS.sha256')))
print('done',str(folder))
PY
