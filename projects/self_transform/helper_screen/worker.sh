#!/bin/bash
# Run from a private copy of the worker files. No answer key belongs here.
# usage: worker.sh inkling REQUESTS OUT
#        worker.sh helper  REQUESTS OUT PIN THREADS THINK_TOKENS
set -euo pipefail
umask 077
role=$1; data=$2; out=$3
[[ "$role" == inkling || "$role" == helper ]]
test -e "$data"
test ! -e "$out"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
sha256sum --quiet -c WORKER.sha256
echo "[run-contract] run_name=helper_screen_${role}_$(basename "$out") pairs_input_spec=$data resume_from=none resume_stage=none decode=closed_set_argmax eval_dataset_paths=$data device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=after_train"
if [[ "$role" == helper ]]; then
  : "${RUNTIME:?local llama.cpp b13000 directory}"
  : "${HELPER:?helper GGUF}"
  pin=$4; threads=$5; think=$6
  context=512
  if [[ "$think" != 0 ]]; then context=2048; fi
  exec nice -n 12 python3 -Bu peer.py "$data" "$out" --pin "$pin" --threads "$threads" --think "$think" --context "$context" --keep
fi
: "${MODEL:?provisioned Inkling directory}"
: "${BLAKE:?Doppler src/storage/blake3.js}"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
test "$(sha256sum "$BLAKE" | cut -d ' ' -f1)" = 8b10e1697b9eac0c479c7aff1f4789bf4226f98f7c4b6f26cc55052723f57985
if [[ ! -e expert.so ]]; then
  gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror fast.c -lm -o expert.so
fi
if [[ ! -e verified.json ]]; then
  timeout 600 nice -n 12 node check.mjs "$MODEL" "$BLAKE" >verified.json
fi
exec nice -n 12 python3 -Bu inkling.py "$data" "$out"
