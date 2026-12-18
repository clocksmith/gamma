#!/bin/bash
# One locked phase on a private CPU working copy. No prior answer panel.
set -euo pipefail
umask 077
: "${MODEL:?local Inkling checkpoint}"
: "${BLAKE:?Doppler src/storage/blake3.js}"
phase=$1
[[ "$phase" == teaching || "$phase" == evaluation ]]
test ! -e "$phase/out"
test ! -e test.json
test ! -e teach.json
echo "[run-contract] run_name=g3_lesson_choice_$phase pairs_input_spec=$phase/support.json resume_from=none resume_stage=none decode=binary_argmax eval_dataset_paths=$phase/requests.json device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=after_train"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
sha256sum --quiet -c WORKER.sha256
sha256sum --quiet -c "$phase/INPUTS.sha256"
if [[ "$phase" == evaluation ]]; then
  test -s "$phase/policy.json"
  test -s "$phase/strategy.json"
fi
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
test "$(sha256sum "$BLAKE" | cut -d ' ' -f1)" = 8b10e1697b9eac0c479c7aff1f4789bf4226f98f7c4b6f26cc55052723f57985
start=$(date +%s%N)
python3 -B make_reader.py
gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror fast.c -lm -o expert.so
verify=$(date +%s%N)
timeout 600 nice -n 12 node check.mjs "$MODEL" "$BLAKE" >verified.json
run=$(date +%s%N)
timeout 7200 nice -n 12 python3 -Bu probe.py "$phase"
python3 -B - "$phase" "$start" "$verify" "$run" "$(date +%s%N)" <<'PY'
import sys
from common import sha, write
from pathlib import Path
phase=Path(sys.argv[1])
start, verify, run, stop = map(int, sys.argv[2:])
write(phase/'out/ledger.json', dict(elapsed_ns=stop-start, prepare_ns=verify-start,
      verify_ns=run-verify, run_ns=stop-run, worker=sha('WORKER.sha256'),
      data=sha(phase/'INPUTS.sha256'), receipt=sha(phase/'out/receipt.json'),
      verified=sha('verified.json')))
print('complete', str(phase), sha(phase/'out/ledger.json'))
PY
