#!/bin/bash
set -euo pipefail
echo "[run-contract] run_name=paired-objective pairs_input_spec=train.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=validation.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c comparison.sha256
for file in trace.jsonl fits.jsonl results.jsonl gate.json params;do test ! -e "$file";done
python3 -B qualify.py >gate.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
source prepare.sh
nice -n 10 timeout 90m python3 -B train_offset.py >trace.jsonl
python3 -B score_offset.py train.json validation.json predictions.jsonl reference_fits.jsonl reference_results.jsonl fits.jsonl results.jsonl >verdict.json
