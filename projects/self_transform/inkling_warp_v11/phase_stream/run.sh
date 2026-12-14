#!/bin/bash
set -euo pipefail
test ! -e archive
test ! -e verdict.json
case "$*" in ""|--pipe) ;; *) exit 1;; esac
bash lock.sh |cmp - LOCK.sha256
source setup.sh
echo "[run-contract] run_name=iw11-phase-stream pairs_input_spec=LOCK.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../peft_check/pins.json,../peft_live/receipts/start.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
nice -n 10 python3 -B test_stream.py </dev/null
nice -n 10 python3 -B -u experiment.py "$@"
nice -n 10 python3 -B audit_stream.py >verdict.json
head -6 verdict.json
