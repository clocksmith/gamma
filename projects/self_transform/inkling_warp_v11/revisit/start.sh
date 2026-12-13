#!/bin/bash
set -euo pipefail
echo "[run-contract] run_name=archive-optimization pairs_input_spec=train.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=validation.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
source prepare.sh
test ! -e params
for file in trace.jsonl fits.jsonl results.jsonl;do test ! -e "$file";done
nice -n 10 timeout 180m python3 -B fit.py >trace.jsonl
python3 -B score.py train.json validation.json predictions.jsonl fits.jsonl results.jsonl >verdict.json
