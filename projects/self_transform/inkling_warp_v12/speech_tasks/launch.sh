#!/usr/bin/env bash
# Execute from the existing, rank-tested worker root.
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-two-language-skills pairs_input_spec=speech_tasks/phones-inputs.json:fit,speech_tasks/tags-inputs.json:fit resume_from=none resume_stage=none decode=greedy eval_dataset_paths=speech_tasks/phones-inputs.json:dev,speech_tasks/tags-inputs.json:dev device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test "$(cat status-curve)" = 0
test -f slot-ranks/closing.json
test ! -e speech-runs
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION POLICIES SLOT_BASE SLOT_FIT;do sha256sum -c --quiet "$file.sha256";done
(cd speech_tasks && sha256sum -c --quiet LOCK.sha256)
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export LIFT=$PWD/libdeskrank.so PYTHONPATH=$PWD/speech_tasks:$PWD/slot_calls:$PWD
test -s "$LIFT"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
python3 -B - <<'PY'
import sys,torch,transformers
import train_jobs
train_jobs.allowed()
assert not torch.cuda.is_available()
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
PY
nice -n 12 python3 -B speech_tasks/train_jobs.py --checks
nice -n 10 timeout 5h python3 -B -u speech_tasks/train_jobs.py --fit > speech-events.jsonl
test -s speech-runs/closing.json
