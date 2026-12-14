#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-phase-head pairs_input_spec=panel.json resume_from=none resume_stage=none decode=one_of_64 eval_dataset_paths=panel.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e runs
test ! -e trace.jsonl
sha256sum -c LOCK.sha256
sha256sum -c HEAD.sha256
sha256sum -c PANEL.sha256
source prepare.sh
source build.sh
python3 -B panel.py corpus |cmp - panel.json
ln -sf "$MODEL/tokenizer.json" corpus/tokenizer.json
python3 -B layout_head.py corpus |cmp - layout.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
nice -n 10 python3 -B -m unittest test_native test_fit
nice -n 10 python3 -B smoke.py
nice -n 10 timeout 150m python3 -B deploy_turns.py >trace.jsonl
python3 -B audit_head_turns.py . reference/bithead reference/route >verdict.json
tail -5 verdict.json
