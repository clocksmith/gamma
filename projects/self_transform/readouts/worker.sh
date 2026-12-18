#!/bin/bash
# From a private copy of the worker files. No answer key belongs here.
set -euo pipefail
umask 077
: "${MODEL:?provisioned Inkling directory}"
: "${BLAKE:?Doppler src/storage/blake3.js}"
: "${RUNTIME:?local llama.cpp b13000 directory}"
: "${QWEN:?Qwen 3.6 35B A3B Q4_0 GGUF}"
phase=$1
[[ "$phase" == teach || "$phase" == test || "$phase" == peer ]]
if [[ "$phase" == peer ]]; then
  test -e test/ledger.json
  test ! -e test/peer
else
  test ! -e "$phase"
  mkdir "$phase"
fi
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
data=$phase
if [[ "$phase" == peer ]]; then data=test; fi
echo "[run-contract] run_name=g2_readouts_$phase pairs_input_spec=$data.jsonl resume_from=none resume_stage=none decode=binary_argmax eval_dataset_paths=$data.jsonl device=cpu schedule=A_then_B runtime_mode=offline sweep_mode=after_train"
sha256sum --quiet -c WORKER.sha256
sha256sum --quiet -c "$data.sha256"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
test "$(sha256sum "$BLAKE" | cut -d ' ' -f1)" = 8b10e1697b9eac0c479c7aff1f4789bf4226f98f7c4b6f26cc55052723f57985
if [[ "$phase" == peer ]]; then
  sha256sum --quiet -c selection.sha256
  start=$(date +%s%N)
  timeout 1800 nice -n 12 python3 -Bu peer.py test test.jsonl test/peer
  python3 -B - "$start" "$(date +%s%N)" <<'PYTHON'
import sys
from common import sha, write
write('test/helper.json', dict(peer_ns=int(sys.argv[2])-int(sys.argv[1]),
      selection=sha('choices.json'), receipt=sha('test/peer/receipt.json'),
      workers=sha('WORKER.sha256'), data=sha('test.jsonl')))
PYTHON
  echo "peer complete"
  exit 0
fi
start=$(date +%s%N)
gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror fast.c -lm -o expert.so
verify=$(date +%s%N)
timeout 600 nice -n 12 node check.mjs "$MODEL" "$BLAKE" >verified.json
cp verified.json "$phase/"
peer=$(date +%s%N)
if [[ "$phase" == teach ]]; then
  timeout 1800 nice -n 12 python3 -Bu peer.py "$phase" "$phase.jsonl" "$phase/peer"
fi
local_start=$(date +%s%N)
params=()
if [[ "$phase" == test ]]; then
  params=(--fit teach/local --freeze "$(cat lenses.json)")
fi
timeout 7200 nice -n 12 python3 -Bu inkling.py "$phase" "$phase.jsonl" "$phase/local" "${params[@]}"
end=$(date +%s%N)
python3 -B - "$phase" "$start" "$verify" "$peer" "$local_start" "$end" <<'PY'
import sys, platform, subprocess
from pathlib import Path
from common import sha, write
run=Path(sys.argv[1])
times=list(map(int, sys.argv[2:]))
write(run/'ledger.json', dict(elapsed_ns=times[-1]-times[0],
  setup_ns=times[1]-times[0], verify_ns=times[2]-times[1], peer_ns=times[3]-times[2] if run.name == 'teach' else 0,
  inkling_ns=times[4]-times[3], workers=sha('WORKER.sha256'), inputs=sha(run.name+'.sha256'),
  compiler=subprocess.check_output(['gcc','-dumpfullversion'],text=True).strip(),
  cpu=next(line.split(':')[-1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name')),
  node=subprocess.check_output(['node','--version'],text=True).strip(),
  os=platform.system(), arch=platform.machine(), local=sha(run/'local/receipt.json'),
  peer=sha(run/'peer/receipt.json') if run.name == 'teach' else None))
print('complete',run,sha(run/'ledger.json'))
PY
