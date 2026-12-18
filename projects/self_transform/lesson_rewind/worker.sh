#!/bin/bash
set -euo pipefail
umask 077
: "${MODEL:?Inkling weights}"
: "${BLAKE:?Doppler verifier}"
phase=$1
[[ "$phase" == live || "$phase" == cold ]]
test ! -e "$phase/out"
test ! -e wide.py
if [[ "$phase" == live ]]; then
  test ! -e cold
  test ! -e live/answers.json
else
  test ! -e live
fi
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
echo "[run-contract] run_name=lesson_rewind_$phase pairs_input_spec=$phase/jobs.json resume_from=none resume_stage=none decode=binary_argmax eval_dataset_paths=$phase/work.json device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=live"
sha256sum --quiet -c WORKER.sha256
sha256sum --quiet -c "$phase/INPUTS.sha256"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
test "$(sha256sum "$BLAKE" | cut -d ' ' -f1)" = 8b10e1697b9eac0c479c7aff1f4789bf4226f98f7c4b6f26cc55052723f57985
start=$(date +%s%N)
python3 -B - <<'PY'
from pathlib import Path
from common import check
code=Path('cpu.py').read_bytes()
old=b'assert 0 < len(ids) <= 128'
new=b'assert 0 < len(ids) <= 1024'
wide=code.replace(old,new)
check(code.count(old) == 1 and wide.replace(new,old) == code, 'reader source')
with Path('wide.py').open('xb') as f:
    f.write(wide)
PY
gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror fast.c -lm -o expert.so
verify=$(date +%s%N)
timeout 600 nice -n 12 node check.mjs "$MODEL" "$BLAKE" >verified.json
setup=$(date +%s%N)
timeout 7200 nice -n 12 python3 -Bu run.py "$phase"
python3 -B - "$phase" "$start" "$verify" "$setup" "$(date +%s%N)" <<'PY'
import sys
from common import sha, write
from pathlib import Path
phase=Path(sys.argv[1])
start, verify, setup, stop=map(int,sys.argv[2:])
write(phase/'out/ledger.json',dict(elapsed_ns=stop-start, compile_ns=verify-start, verify_ns=setup-verify,
      run_ns=stop-setup, inputs=sha(phase/'INPUTS.sha256'), worker=sha('WORKER.sha256'),
      receipt=sha(phase/'out/receipt.json'), verified=sha('verified.json')))
print('completed',phase)
PY
