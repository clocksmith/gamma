#!/bin/bash
# In the restricted directory created with live/stage.sh, after adding the binary readout.
set -euo pipefail
umask 077
: "${MODEL:?provisioned Inkling checkpoint}"
: "${BLAKE:?Doppler src/storage/blake3.js}"
: "${RUNTIME:?provisioned llama.cpp b13000}"
: "${QWEN:?provisioned local Qwen GGUF}"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
echo "[run-contract] run_name=g2_readouts_live pairs_input_spec=test.jsonl resume_from=none resume_stage=none decode=binary_argmax eval_dataset_paths=test.jsonl device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=live"
test ! -e served
test ! -e test.json
test ! -e choices.json
test ! -e decisions.json
test ! -e teach
test ! -e test
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 85983232
sha256sum --quiet -c LIVE.sha256
sha256sum --quiet -c FROZEN.sha256
test "$(sha256sum "$BLAKE" | cut -d ' ' -f1)" = 8b10e1697b9eac0c479c7aff1f4789bf4226f98f7c4b6f26cc55052723f57985
start=$(date +%s%N)
gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror fast.c -lm -o expert.so
verify=$(date +%s%N)
timeout 600 nice -n 12 node check.mjs "$MODEL" "$BLAKE" >verified.json
launch=$(date +%s%N)
timeout 3600 nice -n 12 python3 -Bu serve.py
python3 -B - "$start" "$verify" "$launch" "$(date +%s%N)" <<'PY'
import sys
from common import sha, write
start, verify, launch, end = map(int, sys.argv[1:])
write('served/ledger.json', dict(elapsed_ns=end-start, compile_ns=verify-start,
      verify_ns=launch-verify, process_ns=end-launch, receipt=sha('served/receipt.json'),
      sources=sha('LIVE.sha256'), inputs=sha('FROZEN.sha256'), verified=sha('verified.json')))
PY
echo 'completed'
