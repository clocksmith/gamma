#!/bin/bash
set -euo pipefail
test "$#" -eq 1 && test "$1" == --public-factors || { echo 'Requires --public-factors to load the pinned AntiLoop teacher.'; exit 2; }
echo "[run-contract] run_name=iw12-turns pairs_input_spec=selected.json,retain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=selected.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for f in LOCK.sha256 QUALIFY.sha256 PUBLIC.sha256 TRAIN.sha256;do sha256sum -c "$f";done
source prepare.sh
python3 -B test_turns.py
python3 -B check_cache.py
python3 -B read_cases.py public "$MODEL/tokenizer.json" | cmp - selected.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir episode
date -u
nice -n 10 timeout 120m python3 -B -u play.py --public-factors >record.jsonl
python3 -B audit_turns.py episode . >verdict.json
date -u
