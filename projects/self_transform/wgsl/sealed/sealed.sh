#!/bin/bash
# Run from the worker copy. sealed.sh REQUESTS OUT. generate.sh's environment on the sealed requests: no thought first, then thinking.
set -euo pipefail
umask 077
requests=$1; out=$2
mkdir "$out"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1
: "${MODEL:?provisioned Inkling directory}"
for f in WORKER THINK PASSES WGSL DIRECT; do sha256sum --quiet -c $f.sha256; done
test "$(sha256sum < "$requests" | cut -d' ' -f1)" = c3c23d25b267a795e8b89381c10c1685e7eadce6d3f4397520510b087929eaf6
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
rc=0
for job in "direct direct.py" "think generate.py"; do
  set -- $job
  test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
  echo "[run-contract] run_name=wgsl_sealed_$1 pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=t0.2-p3,t0.2-p3-notes runtime_mode=cpu sweep_mode=after_train"
  nice -n 12 python3 -Bu "$2" "$requests" "$out/$1" --notes notes.txt --arms t0.2-p3 t0.2-p3-notes || { rc=$?; break; }
done
echo "$rc" > "$out/status"
