#!/bin/bash
set -euo pipefail
test "$#" -eq 1 && test "$1" == --public-factors || { echo 'Requires --public-factors for the three pinned public releases.'; exit 2; }
echo "[run-contract] run_name=iw12-teachers pairs_input_spec=panel12.json,retain.json resume_from=none resume_stage=none decode=reference_prefix_and_greedy eval_dataset_paths=panel12.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for file in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256;do sha256sum -c "$file";done
source prepare.sh
python3 -B test12.py
python3 -B corpus.py data "$MODEL/tokenizer.json" | cmp - panel12.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir observed
date -u
nice -n 10 timeout 180m python3 -B -u measure.py --public-factors >progress.jsonl
python3 -B judge12.py observed . >verdict.json
date -u
